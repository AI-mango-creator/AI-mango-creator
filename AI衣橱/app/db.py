import json
import os
import sqlite3
from contextlib import closing, contextmanager
from contextvars import ContextVar
from pathlib import Path

from app.models import SourcedModel

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.getenv("APP_DATA_DIR", PROJECT_ROOT / "data")) / "app.db"
MIGRATION_PATH = Path(__file__).resolve().parent / "migrations" / "001_init.sql"
held_owner_lock = ContextVar('held_owner_lock', default=None)
owner_access_check = ContextVar('owner_access_check', default=None)


def connect_db(db_path: Path = DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db(db_path: Path = DB_PATH) -> None:
    path = Path(db_path)
    (path.parent / "uploads").mkdir(parents=True, exist_ok=True)
    with closing(connect_db(path)) as connection, connection:
        try:
            connection.create_function("opaque_item_id", 2,
                                       lambda owner, item: opaque_item_id(path, owner, item), deterministic=True)
            # DDL与版本号同一事务；锁内重新读版本，重复/并发启动都不重复加列。
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            for migration in sorted(MIGRATION_PATH.parent.glob("[0-9][0-9][0-9]_*.sql")):
                number = int(migration.name.split("_", 1)[0])
                if number <= version:
                    continue
                statement = ""
                for line in migration.read_text(encoding="utf-8").splitlines(keepends=True):
                    statement += line
                    if sqlite3.complete_statement(statement):
                        if statement.strip().upper() not in {"BEGIN;", "COMMIT;"}:
                            # 恢复旧版本号的库可能已有006列；仅核对这一个已知DDL，其他错误仍抛出。
                            added_group = (
                                statement.strip().startswith("ALTER TABLE wardrobe_items ADD COLUMN wardrobe_group")
                                and any(row["name"] == "wardrobe_group" and row["type"].upper() == "TEXT"
                                        for row in connection.execute("PRAGMA table_info(wardrobe_items)"))
                            )
                            added_provider = any(
                                statement.strip().startswith('ALTER TABLE tryon_jobs ADD COLUMN '+column+' ')
                                and any(r['name']==column and r['type'].upper()=='TEXT' for r in connection.execute('PRAGMA table_info(tryon_jobs)'))
                                for column in ('provider_version','provider_base_url'))
                            if not added_group and not added_provider:
                                connection.execute(statement)
                        statement = ""
                if statement.strip():
                    raise sqlite3.OperationalError("迁移SQL语句不完整。")
                connection.execute(f"PRAGMA user_version = {number}")
        except sqlite3.Error:
            connection.rollback()
            raise


def to_db_values(record: SourcedModel) -> dict:
    values = record.model_dump(mode="json")
    return {
        field: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
        for field, value in values.items()
    }


# 配额只保留匿名当日计数；盐和锁均在忽略提交的本地data目录。
def quota_key(db_path: Path, owner_id: str) -> str:
    import fcntl
    import hashlib
    import os
    import secrets
    from uuid import UUID

    owner_id = str(UUID(owner_id))
    salt_file = Path(db_path).parent / ".quota_salt"
    salt_file.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(salt_file, os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "r+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        os.fchmod(stream.fileno(), 0o600)
        salt = stream.read()
        if not salt:
            salt = secrets.token_hex(32).encode("ascii")
            stream.write(salt)
            stream.flush()
            os.fsync(stream.fileno())
    return hashlib.sha256(owner_id.encode("ascii") + salt).hexdigest()


def _quota_day(now=None):
    from datetime import datetime, time, timedelta
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("Asia/Shanghai")
    current = (now or datetime.now(zone)).astimezone(zone)
    next_day = datetime.combine(current.date() + timedelta(days=1), time.min, tzinfo=zone)
    return current, current.date().isoformat(), next_day


def expire_quotas(db_path: Path, *, now=None) -> int:
    _, day, _ = _quota_day(now)
    with closing(connect_db(db_path)) as connection, connection:
        old = connection.execute("DELETE FROM daily_quotas WHERE day < ?", (day,)).rowcount
        old += connection.execute('DELETE FROM tryon_daily_quotas WHERE day < ?', (day,)).rowcount
        old += connection.execute('DELETE FROM point_daily_claims WHERE day < ?', (day,)).rowcount
        old += connection.execute("DELETE FROM personal_write_receipts WHERE day < ? AND purpose<>'clear'", (day,)).rowcount
        old += connection.execute('DELETE FROM auth_device_quotas WHERE day < ?', (day,)).rowcount
        return old


def reserve_quota(db_path: Path, owner_id: str, ability: str, *, now=None) -> None:
    from fastapi import HTTPException

    limits = {"recognition": (20, "识别照片"), "composition": (30, "生成搭配")}
    if ability not in limits:
        raise ValueError("配额能力无效。")
    maximum, label = limits[ability]
    key = quota_key(db_path, owner_id)
    with closing(connect_db(db_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        # 取锁可能跨午夜；持写锁后才决定归属日，不能复活昨天的额度行。
        current, day, next_day = _quota_day(now)
        connection.execute("DELETE FROM daily_quotas WHERE day < ?", (day,))
        if os.getenv("APP_SHARE_MODE") == "1":
            total_limit = int(os.getenv(f"APP_SHARE_{ability.upper()}_LIMIT", str(maximum)))
            if total_limit <= 0:
                raise ValueError("分享模式全站配额必须是正整数。")
            total = connection.execute(f"SELECT coalesce(sum({ability}),0) FROM daily_quotas WHERE day=?", (day,)).fetchone()[0]
            if total >= total_limit:
                raise HTTPException(429, f"测试服务今日{label}总额度已用完，请明天再试。",
                                    headers={"Retry-After": str(max(1, int((next_day-current).total_seconds())))})
        connection.execute("INSERT INTO daily_quotas(owner_hash, day, expires_at) VALUES (?,?,?) "
                           "ON CONFLICT(owner_hash, day) DO NOTHING", (key, day, next_day.isoformat()))
        accepted = connection.execute(
            f"UPDATE daily_quotas SET {ability}={ability}+1 WHERE owner_hash=? AND day=? AND {ability}<?",
            (key, day, maximum),
        ).rowcount
        if accepted:
            from app.services.auth_quota import reserve
            reserve(connection, day, ability)
    if not accepted:
        raise HTTPException(429, f"今日{label}已达{maximum}次上限，请明天再试。",
                            headers={"Retry-After": str(max(1, int((next_day-current).total_seconds())))})


@contextmanager
def owner_lock(db_path: Path, owner_id: str):
    import fcntl

    directory = Path(db_path).parent / ".owner-locks"
    directory.mkdir(parents=True, exist_ok=True)
    # 固定64桶，不永久保留可关联单个设备的hash文件，也不因任意UUID请求无限增inode。
    bucket = int(quota_key(db_path, owner_id)[:8], 16) % 64
    if held_owner_lock.get() == (str(Path(db_path).resolve()), bucket):
        if owner_access_check.get():
            owner_access_check.get()()
        yield
        return
    with (directory / f"{bucket:02}.lock").open("a+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        if owner_access_check.get():
            owner_access_check.get()()
        yield


def opaque_item_id(db_path: Path, owner_id: str, reference_id: str) -> str:
    """开发seed与旧owned ID迁移共用映射，不把设备UUID发进URL或模型候选。"""
    import hashlib
    from uuid import UUID

    own_hex = UUID(owner_id).hex
    ordinal = ""
    if reference_id.startswith(own_hex + ":"):
        reference_id = reference_id[len(own_hex) + 1:]
    elif reference_id.startswith("U" + own_hex):
        reference_id, index = reference_id[len(own_hex) + 1:].rsplit("-", 1)
        reference_id = "upload:" + reference_id
        ordinal = "-" + index
    digest = hashlib.sha256((quota_key(db_path, owner_id) + ":item:" + reference_id).encode()).hexdigest()
    return "I" + digest[:32] + ordinal


# T21: opaque short-lived tickets plus same-day anonymous rejection ledger.
def issue_tryon_ticket(db_path, owner_id, product_id, *, now=None):
    import base64
    import hashlib
    import hmac
    from uuid import uuid4

    key = quota_key(db_path, owner_id)
    current, _, midnight = _quota_day(now)
    values = {"owner": key, "product": product_id, "request": str(uuid4()),
                  "expires": min(current.timestamp()+900, midnight.timestamp())}
    data = base64.urlsafe_b64encode(json.dumps(values, sort_keys=True).encode()).decode()
    secret = (Path(db_path).parent/'.quota_salt').read_bytes()
    signature = hmac.new(secret, data.encode(), hashlib.sha256).hexdigest()
    return {"ticket": data+'.'+signature, "request_id": values['request'], "expires_at": values['expires']}


def reserve_tryon(db_path, owner_id, product_id, ticket, digest, *, now=None, provider_version='fashn.tryon-v1.6', provider_base_url='', budget_path=None):
    import base64
    import hashlib
    import hmac
    from uuid import uuid4

    from fastapi import HTTPException

    from app.models import TryonJob

    key = quota_key(db_path, owner_id)
    try:
        data, signature = ticket.split('.')
        secret = (Path(db_path).parent/'.quota_salt').read_bytes()
        if not hmac.compare_digest(signature, hmac.new(secret, data.encode(), hashlib.sha256).hexdigest()):
            raise ValueError()
        value = json.loads(base64.urlsafe_b64decode(data))
        if value['owner'] != key or value['product'] != product_id:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, '试穿凭据无效，请重新确认试穿。') from None
    budget = Path(budget_path or db_path).resolve()
    aliyun = provider_version == 'aliyun.wan2.7-image.tryon-v1'
    if aliyun and not budget.is_file():
        raise HTTPException(503, '试穿预算账本缺失，已停止在线生成。')
    with closing(connect_db(db_path)) as db, db:
        prefix = ''
        if aliyun and budget != Path(db_path).resolve():
            db.execute('ATTACH DATABASE ? AS budgetdb', (str(budget),))
            prefix = 'budgetdb.'
        if aliyun:
            for schema in ('main', 'budgetdb') if prefix else ('main',):
                if db.execute(f'PRAGMA {schema}.journal_mode').fetchone()[0] == 'wal':
                    raise HTTPException(503, '试穿预算库模式不受支持，请联系维护者。')
        db.execute('BEGIN IMMEDIATE')
        current, day, midnight = _quota_day(now)
        if value['expires'] <= current.timestamp():
            raise HTTPException(409, '操作已过期，请重新确认试穿；已选照片可保留。')
        old = db.execute('SELECT * FROM tryon_jobs WHERE owner_id=? AND request_id=?', (owner_id, value['request'])).fetchone()
        if old:
            if old['request_hash'] != digest:
                raise HTTPException(409, '同一试穿请求内容已变化，请重新确认。')
            return dict(old), True
        db.execute('DELETE FROM tryon_daily_quotas WHERE day<?', (day,))
        db.execute('INSERT INTO tryon_daily_quotas(owner_hash,day,expires_at) VALUES (?,?,?) ON CONFLICT DO NOTHING', (key, day, midnight.isoformat()))
        quota = db.execute('SELECT * FROM tryon_daily_quotas WHERE owner_hash=? AND day=?', (key, day)).fetchone()
        seen = json.loads(quota['tryon_request_hashes'])
        request_hash = hashlib.sha256((key+value['request']).encode()).hexdigest()
        if request_hash in seen:
            raise HTTPException(410, '此试穿已删除，请重新确认后创建新任务。')
        if quota['tryon'] >= 3:
            raise HTTPException(429, '今日试穿已达3次上限，请明天再试。')
        from app.services.auth_quota import reserve
        reserve(db, day, 'tryon')
        if os.getenv('APP_SHARE_MODE') == '1' and db.execute('SELECT coalesce(sum(tryon),0) FROM tryon_daily_quotas WHERE day=?', (day,)).fetchone()[0] >= 10:
            raise HTTPException(429, '测试服务今日试穿总额度已用完，请明天再试。')
        if aliyun:
            budget_id, remaining = tryon_budget_state(db, prefix)
            if remaining < 1:
                raise HTTPException(429, '本轮在线试穿体验额度已用完，请联系维护者确认新预算。')
            db.execute(f'UPDATE {prefix}tryon_provider_budgets SET spent=spent+1 WHERE id=?', (budget_id,))
        job = TryonJob(provider_version=provider_version, provider_base_url=provider_base_url, id='T'+uuid4().hex, owner_id=owner_id, request_id=value['request'],
                       request_hash=digest, product_id=product_id, created_at=current.timestamp())
        values = to_db_values(job)
        db.execute(f"INSERT INTO tryon_jobs ({','.join(values)}) VALUES ({','.join(':'+x for x in values)})", values)
        db.execute('UPDATE tryon_daily_quotas SET tryon=tryon+1,tryon_request_hashes=? WHERE owner_hash=? AND day=?', (json.dumps(seen+[request_hash]), key, day))
        return dict(db.execute('SELECT * FROM tryon_jobs WHERE id=?', (job.id,)).fetchone()), False


def initialize_tryon_budget(path):
    """Explicit operator action only; never resets an existing budget."""
    init_db(path)
    with closing(connect_db(path)) as db, db:
        db.execute("INSERT INTO tryon_provider_budgets VALUES ('t24-initial',0,20,300,'{}') ON CONFLICT DO NOTHING")


def tryon_budget_state(db, prefix=''):
    """Only explicitly authorized fixed batches; never infer grants from dates."""
    from fastapi import HTTPException
    if prefix not in ('', 'budgetdb.'):
        raise ValueError('Invalid budget schema')
    rows = {r['id']: r for r in db.execute(f"SELECT * FROM {prefix}tryon_provider_budgets WHERE id IN ('t24-initial','t27-20261130')")}
    initial = rows.get('t24-initial')
    extension = rows.get('t27-20261130')
    if initial is None or (extension is not None and initial['spent'] != 3):
        raise HTTPException(503, '试穿预算记录缺失或不一致，在线生成已暂停。')
    for row in rows.values():
        if row['unit_fen'] != 20 or row['limit_fen'] != 300 or not 0 <= row['spent'] <= 3:
            raise HTTPException(503, '试穿预算配置不一致，在线生成已暂停。')
    active = extension if extension is not None else initial
    return active['id'], max(0, min(3-active['spent'], (active['limit_fen']-active['spent']*20)//20))


def authorize_tryon_extension(path):
    """Operator-only T27 grant approved 2026-11-30; idempotent, not an HTTP API."""
    from fastapi import HTTPException
    if not Path(path).is_file():
        raise HTTPException(503, '原试穿预算账本不存在，不能追加。')
    with closing(connect_db(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        tryon_budget_state(db)
        initial = db.execute("SELECT spent FROM tryon_provider_budgets WHERE id='t24-initial'").fetchone()
        if initial['spent'] != 3:
            raise HTTPException(409, '原试穿批次尚未用完，不能重复追加。')
        from app.models import TryonProviderBudget
        values = to_db_values(TryonProviderBudget(id='t27-20261130', sources={'id':'user'}))
        db.execute("INSERT INTO tryon_provider_budgets(id,spent,unit_fen,limit_fen,sources) VALUES (:id,:spent,:unit_fen,:limit_fen,:sources) ON CONFLICT DO NOTHING", values)
