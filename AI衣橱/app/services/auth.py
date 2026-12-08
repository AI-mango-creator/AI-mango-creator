"""Phone accounts own existing UUID spaces; browser cookies never choose another account."""
import asyncio
import base64
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from contextlib import asynccontextmanager, closing
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.db import _quota_day, connect_db, quota_key
from app.services import auth_quota, sms

SESSION_COOKIE = 'wardrobe_session'
GUEST_COOKIE = 'wardrobe_guest'
ANCHOR_COOKIE = 'wardrobe_anchor'
LIFETIME = 30 * 86400


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def secret(path):
    file = Path(path).parent / '.auth-key'
    fd = os.open(file, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+b') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        os.fchmod(stream.fileno(), 0o600)
        key = stream.read()
        if not key:
            key = secrets.token_bytes(32)
            stream.write(key)
            stream.flush()
            os.fsync(stream.fileno())
    return key


def mac(path, purpose, value):
    return hmac.new(secret(path), (purpose + ':' + value).encode(), hashlib.sha256).hexdigest()


def sign(path, purpose, owner, ttl=LIFETIME):
    value = base64.urlsafe_b64encode(json.dumps({'id': owner, 'nonce': secrets.token_urlsafe(24), 'exp': time.time() + ttl}).encode()).decode()
    return value + '.' + mac(path, purpose, value)


def unsign(path, purpose, value):
    try:
        raw, sig = value.split('.')
        if not hmac.compare_digest(sig, mac(path, purpose, raw)):
            raise ValueError()
        data = json.loads(base64.urlsafe_b64decode(raw))
        owner = str(UUID(data['id']))
        if data['exp'] <= time.time() or not data['nonce']:
            raise ValueError()
        return owner
    except (ValueError, TypeError, KeyError, AttributeError, UnicodeError):
        return None


@dataclass
class Identity:
    owner: str
    guest: str
    guest_cookie: str
    anchor_cookie: str
    anchor: str
    state: str = 'guest'
    session: dict | None = None


def is_claimed(path, owner):
    with closing(connect_db(path)) as db:
        return bool(db.execute('SELECT 1 FROM auth_accounts WHERE owner_id=?', (owner,)).fetchone())


def resolve(request, path, header_owner, *, bootstrap=False, ignore_session=False):
    guest_cookie = request.cookies.get(GUEST_COOKIE, '')
    guest = unsign(path, 'guest', guest_cookie)
    if not guest:
        guest = header_owner
        guest_cookie = sign(path, 'guest', guest)
    token = None if ignore_session else request.cookies.get(SESSION_COOKIE)
    row = None
    if token:
        with closing(connect_db(path)) as db:
            row = db.execute('SELECT s.*,a.owner_id,a.phone_masked FROM auth_sessions s JOIN auth_accounts a ON a.id=s.account_id WHERE token_hash=?', (digest(token),)).fetchone()
        if not row or row['revoked'] or row['expires_at'] <= time.time():
            raise HTTPException(401, '登录已失效，请重新登录。')
        row = dict(row)
        if row['browser_hash'] != digest(guest_cookie):
            raise HTTPException(401, '登录上下文已变化，请重新登录。')
    if row:
        owner = row['owner_id'] or row['guest_id']
        state = 'authenticated' if row['owner_id'] else 'pending'
    else:
        owner, state = guest, 'guest'
        if is_claimed(path, owner):
            # A pre-login refresh can arrive after the claim. Replacing its
            # guest cookie would overwrite the new session's browser binding.
            if not bootstrap or (request.cookies.get(GUEST_COOKIE) and not ignore_session):
                raise HTTPException(401, '此衣橱已绑定手机号，请登录后访问。')
            if not hasattr(request.state, 'replacement_guest'):
                request.state.replacement_guest = str(uuid4())
                request.state.replacement_guest_cookie = sign(path, 'guest', request.state.replacement_guest)
            guest = owner = request.state.replacement_guest
            guest_cookie = request.state.replacement_guest_cookie
        elif header_owner != guest:
            raise HTTPException(409, '设备身份已变化，请重新打开页面。')
    anchor_cookie = request.cookies.get(ANCHOR_COOKIE, '')
    anchor_id = unsign(path, 'anchor', anchor_cookie)
    if not anchor_id:
        if row:
            raise HTTPException(401, '登录设备凭证已失效，请重新登录。')
        if request.cookies.get(GUEST_COOKIE) and not bootstrap:
            raise HTTPException(409, '设备验证已失效，请重新打开应用。')
        anchor_cookie = sign(path, 'anchor', str(uuid4()), 365 * 86400)
        anchor_id = unsign(path, 'anchor', anchor_cookie)
    anchor = mac(path, 'anchor-id', anchor_id)
    if row and row['anchor_hash'] != anchor:
        raise HTTPException(401, '登录设备凭证已变化，请重新登录。')
    return Identity(owner, guest, guest_cookie, anchor_cookie, anchor, state, row)


def version(path, identity):
    basis = identity.session['version'] if identity.session else identity.guest_cookie
    return mac(path, 'version', basis + ':' + identity.owner + ':' + identity.state)


def csrf(path, identity):
    return identity.session['csrf'] if identity.session else mac(path, 'csrf', identity.guest_cookie)


def view(path, identity):
    cfg = sms.configuration(path)
    return {'state': identity.state, 'owner_id': identity.owner, 'identity_version': version(path, identity),
            'csrf': csrf(path, identity), 'phone_masked': identity.session['phone_masked'] if identity.session else None,
            'sms_available': bool(cfg.get('enabled') and cfg.get('send_limit', 0) > 0)}


def origin(request):
    allowed = os.getenv('AUTH_PUBLIC_ORIGIN', 'https://39.105.35.227,http://localhost:5173,http://127.0.0.1:5173').split(',')
    if request.headers.get('origin', '').rstrip('/') not in {v.strip().rstrip('/') for v in allowed}:
        raise HTTPException(403, '请求来源无效，请从应用页面重试。')


def validate(request, path, identity, *, bootstrap=False):
    if bootstrap:
        return
    modern = bool(request.cookies.get(GUEST_COOKIE) or request.cookies.get(SESSION_COOKIE))
    if modern:
        if request.headers.get('X-Identity-Version') != version(path, identity) or request.headers.get('X-Device-ID') != identity.owner:
            raise HTTPException(409, '账号身份已变化，请重新打开页面。')
        if request.method not in {'GET', 'HEAD', 'OPTIONS'}:
            origin(request)
            if not hmac.compare_digest(request.headers.get('X-CSRF-Token', ''), csrf(path, identity)):
                raise HTTPException(403, '验证上下文已失效，请刷新后重试。')
    if request.url.path.startswith('/api/auth/'):
        if not request.cookies.get(GUEST_COOKIE):
            raise HTTPException(409, '请先打开登录入口。')
        if request.method not in {'GET', 'HEAD'}:
            origin(request)
    elif identity.state == 'pending':
        raise HTTPException(409, '请先选择是否绑定当前资料。')


@asynccontextmanager
async def owner_lease(path, owner):
    """Hold the existing bucket lock across a request without blocking the event loop."""
    from app.db import held_owner_lock
    directory = Path(path).parent / '.owner-locks'
    directory.mkdir(parents=True, exist_ok=True)
    bucket = int(quota_key(path, owner)[:8], 16) % 64
    file = (directory / f'{bucket:02}.lock').open('a+b')
    marker = None
    try:
        while True:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(.01)
        marker = held_owner_lock.set((str(Path(path).resolve()), bucket))
        yield
    finally:
        if marker is not None:
            held_owner_lock.reset(marker)
        file.close()


def cookies(response, request, identity, token=None):
    insecure_local = os.getenv('AUTH_ALLOW_INSECURE_LOCAL') == '1' and request.url.hostname in {'localhost', '127.0.0.1', '::1'}
    options = {'httponly': True, 'secure': not insecure_local, 'samesite': 'lax', 'path': '/api'}
    if identity.guest_cookie != request.cookies.get(GUEST_COOKIE):
        response.set_cookie(GUEST_COOKIE, identity.guest_cookie, max_age=LIFETIME, **options)
    if identity.anchor_cookie != request.cookies.get(ANCHOR_COOKIE):
        response.set_cookie(ANCHOR_COOKIE, identity.anchor_cookie, max_age=365 * 86400, **options)
    if token is not None:
        ttl = max(1, int(identity.session['expires_at'] - time.time())) if identity.session else LIFETIME
        response.set_cookie(SESSION_COOKIE, token, max_age=ttl, **options)


def seed_anchor(path, identity):
    if identity.state != 'guest':
        return
    _, day, _ = _quota_day()
    with closing(connect_db(path)) as db, db:
        auth_quota.seed(db, path, identity.anchor, identity.owner, day)


def phone_number(value):
    value = value.strip().replace(' ', '')
    value = value.removeprefix('+86')
    if not re.fullmatch(r'1[3-9][0-9]{9}', value):
        raise HTTPException(400, '请输入有效的中国大陆手机号。')
    return value


def send_code(path, identity, raw_phone, ip):
    if identity.state != 'guest':
        raise HTTPException(409, '请先完成当前登录或退出后重试。')
    phone = phone_number(raw_phone)
    cfg = sms.configuration(path)
    limit = cfg.get('send_limit', 0)
    if not cfg.get('enabled') or not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise HTTPException(503, '短信登录暂未开放，请稍后再试。')
    now = time.time()
    key, browser, ip_hash = mac(path, 'phone', phone), identity.anchor, mac(path, 'ip', ip)
    batch, challenge = str(cfg.get('budget_id', 'initial')), secrets.token_urlsafe(24)
    with closing(connect_db(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        rows = db.execute('SELECT created_at FROM auth_sms_challenges WHERE phone_hmac=? AND created_at>?', (key, now - 86400)).fetchall()
        if rows and now - max(r['created_at'] for r in rows) < 60:
            raise HTTPException(429, '请等待60秒后再获取验证码。', headers={'Retry-After': '60'})
        if len(rows) >= 10 or sum(r['created_at'] > now - 3600 for r in rows) >= 5:
            raise HTTPException(429, '验证码请求过于频繁，请稍后再试。')
        for column, value, hourly, daily in [('browser_hash', browser, 5, 10), ('ip_hash', ip_hash, 20, 100)]:
            rows = db.execute(f'SELECT created_at FROM auth_sms_challenges WHERE {column}=? AND created_at>?', (value, now - 86400)).fetchall()
            if len(rows) >= daily or sum(r['created_at'] > now - 3600 for r in rows) >= hourly:
                raise HTTPException(429, '验证码请求过于频繁，请稍后再试。')
        if db.execute('SELECT COUNT(*) FROM auth_sms_challenges WHERE budget_id=?', (batch,)).fetchone()[0] >= limit:
            raise HTTPException(429, '本轮短信登录额度已用完，请稍后再试。')
        if db.execute("SELECT 1 FROM auth_sms_challenges WHERE phone_hmac=? AND expires_at>? AND state IN ('sending','verifying')",
                      (key, now)).fetchone():
            raise HTTPException(409, '验证码正在处理中，请稍后重试。')
        # PNVS OutId is a tracking ID. Expire older challenges before
        # calling PNVS so a new code can only authorize the new browser.
        db.execute("UPDATE auth_sms_challenges SET expires_at=? WHERE phone_hmac=? AND expires_at>? AND state IN ('sent','unknown')",
                   (now, key, now))
        db.execute('INSERT INTO auth_sms_challenges(id,phone_hmac,guest_id,guest_hash,browser_hash,ip_hash,budget_id,created_at,expires_at,state) VALUES (?,?,?,?,?,?,?,?,?,?)',
                   (challenge, key, identity.guest, digest(identity.guest_cookie), browser, ip_hash, batch, now, now + 300, 'sending'))
    try:
        sms.send(phone, challenge, path)
    except (HTTPException, TimeoutError, OSError, ValueError):
        with closing(connect_db(path)) as db, db:
            db.execute("UPDATE auth_sms_challenges SET state='unknown' WHERE id=?", (challenge,))
        raise HTTPException(503, '验证码发送结果暂未确认，请稍后重试，勿连续发送。') from None
    with closing(connect_db(path)) as db, db:
        db.execute("UPDATE auth_sms_challenges SET state='sent' WHERE id=?", (challenge,))
    return {'challenge_id': challenge, 'retry_after': 60}


def verify_code(path, identity, raw_phone, code, challenge):
    if identity.state != 'guest':
        raise HTTPException(409, '此登录请求已处理，请完成当前步骤。')
    phone = phone_number(raw_phone)
    key = mac(path, 'phone', phone)
    with closing(connect_db(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT * FROM auth_sms_challenges WHERE id=?', (challenge,)).fetchone()
        if not row or row['phone_hmac'] != key or row['browser_hash'] != identity.anchor or row['guest_id'] != identity.guest or row['guest_hash'] != digest(identity.guest_cookie):
            raise HTTPException(400, '验证码请求无效，请重新获取。')
        if row['expires_at'] <= time.time() or row['attempts'] >= 5 or row['state'] == 'consumed':
            raise HTTPException(410, '验证码已失效，请重新获取。')
        if row['state'] not in {'sent', 'unknown'}:
            raise HTTPException(409, '验证码正在处理中，请稍后重试。')
        db.execute("UPDATE auth_sms_challenges SET attempts=attempts+1,state='verifying' WHERE id=?", (challenge,))
    try:
        passed = sms.verify(phone, code, challenge, path)
    except (HTTPException, TimeoutError, OSError, ValueError):
        with closing(connect_db(path)) as db, db:
            db.execute("UPDATE auth_sms_challenges SET state='sent' WHERE id=? AND state='verifying'", (challenge,))
        raise HTTPException(503, '验证码暂时无法核验，请稍后重试。') from None
    token = secrets.token_urlsafe(32)
    renewed_guest = sign(path, 'guest', identity.guest)
    with closing(connect_db(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        if not passed:
            db.execute("UPDATE auth_sms_challenges SET state='sent' WHERE id=?", (challenge,))
        else:
            row = db.execute('SELECT state,expires_at FROM auth_sms_challenges WHERE id=?', (challenge,)).fetchone()
            if not row or row['state'] != 'verifying' or row['expires_at'] <= time.time():
                raise HTTPException(410, '验证码已失效，请重新获取。')
            db.execute("UPDATE auth_sms_challenges SET state='consumed' WHERE id=?", (challenge,))
            db.execute('INSERT INTO auth_accounts(id,phone_hmac,phone_masked,created_at) VALUES (?,?,?,?) ON CONFLICT(phone_hmac) DO NOTHING',
                       (str(uuid4()), key, phone[:3] + '****' + phone[-4:], time.time()))
            account = db.execute('SELECT * FROM auth_accounts WHERE phone_hmac=?', (key,)).fetchone()
            db.execute('INSERT INTO auth_sessions(token_hash,account_id,guest_id,browser_hash,anchor_hash,csrf,version,expires_at) VALUES (?,?,?,?,?,?,?,?)',
                       (digest(token), account['id'], identity.guest, digest(renewed_guest), identity.anchor, secrets.token_urlsafe(32), secrets.token_urlsafe(32), time.time() + (LIFETIME if account['owner_id'] else 600)))
    if not passed:
        raise HTTPException(400, '验证码错误，请检查后重试。')
    return token, renewed_guest


def preview(path, identity):
    if identity.state != 'pending':
        raise HTTPException(409, '当前账号无需绑定游客资料。')
    if is_claimed(path, identity.guest):
        raise HTTPException(409, '当前游客资料已绑定其他账号，请使用新账号空间。')
    with closing(connect_db(path)) as db:
        return {label: db.execute(f'SELECT COUNT(*) FROM {table} WHERE owner_id=?', (identity.guest,)).fetchone()[0]
                for label, table in [('wardrobe', 'wardrobe_items'), ('profiles', 'body_profiles'), ('tryons', 'tryon_jobs'), ('outfits', 'outfit_sets'), ('ootds', 'personal_ootds')]}


def initialize_account(path, identity, claim):
    if not identity.session:
        raise HTTPException(401, '请先验证手机号。')
    with closing(connect_db(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        account = db.execute('SELECT * FROM auth_accounts WHERE id=?', (identity.session['account_id'],)).fetchone()
        if account['owner_id']:
            return
        if claim:
            if db.execute('SELECT 1 FROM auth_accounts WHERE owner_id=?', (identity.guest,)).fetchone():
                raise HTTPException(409, '当前资料已绑定其他账号，无法重复绑定。')
            if db.execute("SELECT 1 FROM tryon_jobs WHERE owner_id=? AND status IN ('submitting','starting','in_queue','processing','unknown')", (identity.guest,)).fetchone():
                raise HTTPException(409, '当前有未结束的试穿，请确认任务状态后再绑定。')
        owner = identity.guest if claim else str(uuid4())
        db.execute('UPDATE auth_accounts SET owner_id=? WHERE id=? AND owner_id IS NULL', (owner, account['id']))
        db.execute('UPDATE auth_sessions SET expires_at=? WHERE token_hash=?', (time.time() + LIFETIME, identity.session['token_hash']))


def logout(path, token):
    # A same-origin reset can carry a valid token but no resolved session.
    if token:
        with closing(connect_db(path)) as db, db:
            db.execute('UPDATE auth_sessions SET revoked=1 WHERE token_hash=?', (digest(token),))
