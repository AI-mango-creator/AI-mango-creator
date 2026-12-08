from contextlib import closing
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.db import connect_db, init_db
from app.main import app
from app.routers.wardrobe import database_path

ORIGIN = 'https://testserver'
A = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
B = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'


@pytest.fixture
def api(tmp_path, monkeypatch):
    from app.services import auth, sms
    path = tmp_path / 'app.db'
    init_db(path)
    app.dependency_overrides[database_path] = lambda: path
    monkeypatch.setenv('AUTH_PUBLIC_ORIGIN', ORIGIN)
    monkeypatch.setattr(sms, 'configuration', lambda p: {'enabled': True, 'send_limit': 10, 'budget_id': 'test'})
    calls = []
    monkeypatch.setattr(sms, 'send', lambda phone, out_id, p: calls.append((phone, out_id)))
    monkeypatch.setattr(sms, 'verify', lambda phone, code, out_id, p: code == '135790')
    with TestClient(app, base_url=ORIGIN) as client:
        yield client, path, calls, auth
    app.dependency_overrides.pop(database_path, None)


def context(client, guest=A):
    response = client.get('/api/auth/session', headers={'X-Device-ID': guest})
    assert response.status_code == 200, response.text
    return response.json()


def headers(ctx):
    return {'X-Device-ID': ctx['owner_id'], 'X-Identity-Version': ctx['identity_version'],
            'X-CSRF-Token': ctx['csrf'], 'Origin': ORIGIN}


def verify(client, ctx, phone='13800138000'):
    sent = client.post('/api/auth/sms/send', headers=headers(ctx), json={'phone': phone})
    assert sent.status_code == 200, sent.text
    result = client.post('/api/auth/sms/verify', headers=headers(ctx),
                         json={'phone': phone, 'code': '135790', 'challenge_id': sent.json()['challenge_id']})
    assert result.status_code == 200, result.text
    return result.json(), sent.json()['challenge_id']


def test_claim_preserves_data_and_blocks_old_uuid(api):
    client, path, calls, _ = api
    ctx = context(client)
    # Real guest profile saved before authentication; no photo or AI call required.
    with closing(connect_db(path)) as db, db:
        db.execute("INSERT INTO body_profiles(owner_id,height_cm,weight_kg,body_shape,sources) VALUES (?,170,60,'H','{}')", (A,))
    pending, _ = verify(client, ctx)
    assert pending['state'] == 'pending'
    preview = client.get('/api/auth/migration-preview', headers=headers(pending))
    assert preview.json()['profiles'] == 1
    claimed = client.post('/api/auth/claim-guest', headers=headers(pending), json={})
    assert claimed.status_code == 200, claimed.text
    account = claimed.json()
    assert account['owner_id'] == A and account['state'] == 'authenticated'
    assert account['phone_masked'] == '138****8000'
    assert client.get('/api/profile', headers=headers(account)).json()['height_cm'] == 170
    # Missing/current-account cookie cannot be replaced with an anonymous UUID header.
    with TestClient(app, base_url=ORIGIN) as outsider:
        assert outsider.get('/api/profile', headers={'X-Device-ID': A}).status_code == 401
        assert outsider.get('/api/profile', headers={'X-Device-ID': B}).status_code == 200
    assert len(calls) == 1


def test_same_phone_on_other_device_reads_same_account_and_wrong_version_rejected(api, monkeypatch):
    client, _, _, auth = api
    pending, _ = verify(client, context(client))
    account = client.post('/api/auth/claim-guest', headers=headers(pending), json={}).json()
    later = auth.time.time() + 61
    monkeypatch.setattr(auth.time, 'time', lambda: later)
    with TestClient(app, base_url=ORIGIN) as second:
        second_ctx = context(second, B)
        logged, _ = verify(second, second_ctx)
        assert logged['state'] == 'authenticated' and logged['owner_id'] == account['owner_id']
        assert second.get('/api/wardrobe/items', headers=headers(logged)).status_code == 200
        assert second.get('/api/wardrobe/items', headers=headers(second_ctx)).status_code == 409
        denied = headers(logged) | {'X-Device-ID': str(uuid4())}
        assert second.get('/api/wardrobe/items', headers=denied).status_code == 409


def test_csrf_origin_and_one_time_verification(api):
    client, _, calls, _ = api
    ctx = context(client)
    for modified in ({'Origin': 'https://evil.invalid'}, {'X-CSRF-Token': ''}):
        assert client.post('/api/auth/sms/send', headers=headers(ctx) | modified, json={'phone': '13800138000'}).status_code == 403
    pending, challenge = verify(client, ctx)
    replay = client.post('/api/auth/sms/verify', headers=headers(pending), json={'phone': '13800138000', 'code': '135790', 'challenge_id': challenge})
    assert replay.status_code in (409, 410)
    assert len(calls) == 1


def test_logout_revokes_cookie_and_preserves_claimed_space(api):
    client, path, _, _ = api
    pending, _ = verify(client, context(client))
    account = client.post('/api/auth/claim-guest', headers=headers(pending), json={}).json()
    old_cookies = dict(client.cookies)
    out = client.post('/api/auth/logout', headers=headers(account), json={})
    assert out.status_code == 200 and out.json()['owner_id'] != A
    assert out.json()['state'] == 'guest'
    with TestClient(app, base_url=ORIGIN, cookies=old_cookies) as stale:
        assert stale.get('/api/wardrobe/items', headers=headers(account)).status_code == 401
    with closing(connect_db(path)) as db:
        assert db.execute('SELECT owner_id FROM auth_accounts').fetchone()[0] == A


def test_wrong_code_limit_and_cooldown_are_server_side(api):
    client, _, _, _ = api
    ctx = context(client)
    sent = client.post('/api/auth/sms/send', headers=headers(ctx), json={'phone': '13800138000'})
    assert sent.status_code == 200
    assert client.post('/api/auth/sms/send', headers=headers(ctx), json={'phone': '13800138000'}).status_code == 429
    body = {'phone': '13800138000', 'code': '000000', 'challenge_id': sent.json()['challenge_id']}
    for _ in range(5):
        assert client.post('/api/auth/sms/verify', headers=headers(ctx), json=body).status_code == 400
    body['code'] = '135790'
    assert client.post('/api/auth/sms/verify', headers=headers(ctx), json=body).status_code == 410


def test_skip_and_identity_switch_do_not_reset_device_points_or_ai_limits(api):
    client, path, _, _ = api
    from app.db import reserve_quota
    ctx = context(client)
    assert client.post('/api/me/points/check-in', headers=headers(ctx)).json()['awarded'] is True
    # Exhaust the original guest allowance before creating a new account space.
    for _ in range(20):
        reserve_quota(path, A, 'recognition')
    # Re-bootstrap synchronizes existing usage into the same signed browser anchor.
    ctx = context(client)
    pending, _ = verify(client, ctx)
    account = client.post('/api/auth/skip-migration', headers=headers(pending), json={}).json()
    assert account['owner_id'] != A
    assert client.post('/api/me/points/check-in', headers=headers(account)).json()['awarded'] is False
    response = client.post('/api/wardrobe/items', headers=headers(account), data={'draft_id': str(uuid4())}, files={'photo': ('a.jpg', b'\xff\xd8\xffx', 'image/jpeg')})
    assert response.status_code == 429, response.text


def test_expired_session_can_only_recover_through_explicit_same_origin_reset(api):
    client, path, _, _ = api
    pending, _ = verify(client, context(client))
    account = client.post('/api/auth/claim-guest', headers=headers(pending), json={}).json()
    with closing(connect_db(path)) as db, db:
        db.execute('UPDATE auth_sessions SET expires_at=0')
    assert client.get('/api/auth/session', headers={'X-Device-ID': A}).status_code == 401
    reset = {'X-Device-ID': A, 'X-Auth-Reset': '1', 'Origin': ORIGIN}
    assert client.post('/api/auth/logout', headers=reset | {'Origin': 'https://evil.invalid'}, json={}).status_code == 403
    result = client.post('/api/auth/logout', headers=reset, json={})
    assert result.status_code == 200 and result.json()['state'] == 'guest'
    assert result.json()['owner_id'] != account['owner_id']


def test_unknown_send_still_consumes_fixed_budget_and_never_logs_sensitive_values(api, monkeypatch):
    from fastapi import HTTPException

    from app.services import sms
    client, path, _, _ = api
    monkeypatch.setattr(sms, 'configuration', lambda p: {'enabled': True, 'send_limit': 1, 'budget_id': 'one'})
    def fail(*args):
        raise HTTPException(503, '供应商等待超时')
    monkeypatch.setattr(sms, 'send', fail)
    ctx = context(client)
    response = client.post('/api/auth/sms/send', headers=headers(ctx), json={'phone': '13800138000'})
    assert response.status_code == 503
    assert client.post('/api/auth/sms/send', headers=headers(ctx), json={'phone': '13900139000'}).status_code == 429
    with closing(connect_db(path)) as db:
        row = dict(db.execute('SELECT * FROM auth_sms_challenges').fetchone())
        assert row['state'] == 'unknown'
        assert '13800138000' not in str(row)


def test_claim_rotates_pending_identity_and_does_not_reopen_it(api):
    client, _, _, _ = api
    pending, _ = verify(client, context(client))
    account = client.post('/api/auth/claim-guest', headers=headers(pending), json={}).json()
    assert account['identity_version'] != pending['identity_version']
    assert client.get('/api/profile', headers=headers(pending)).status_code == 409


def test_removing_anchor_does_not_bypass_account_or_device_limits(api):
    client, _, _, _ = api
    pending, _ = verify(client, context(client))
    account = client.post('/api/auth/skip-migration', headers=headers(pending), json={}).json()
    assert client.post('/api/me/points/check-in', headers=headers(account)).status_code == 200
    client.cookies.delete('wardrobe_anchor')
    assert client.post('/api/me/points/check-in', headers=headers(account)).status_code == 401
    assert client.get('/api/auth/session', headers={'X-Device-ID': A}).status_code == 401


def test_competing_pending_phone_cannot_preview_claimed_data_but_can_skip(api):
    client, path, _, _ = api
    first_pending, _ = verify(client, context(client))
    with TestClient(app, base_url=ORIGIN) as second:
        second_pending, _ = verify(second, context(second), '13900139000')
        assert client.post('/api/auth/claim-guest', headers=headers(first_pending), json={}).status_code == 200
        with closing(connect_db(path)) as db, db:
            db.execute("INSERT INTO body_profiles(owner_id,height_cm,body_shape,sources) VALUES (?,170,'H','{}')", (A,))
        assert second.get('/api/auth/migration-preview', headers=headers(second_pending)).status_code == 409
        skipped = second.post('/api/auth/skip-migration', headers=headers(second_pending), json={})
        assert skipped.status_code == 200 and skipped.json()['owner_id'] != A


def test_logout_invalidates_old_guest_challenges_and_pending_session_is_short_lived(api):
    client, path, _, auth = api
    ctx = context(client)
    sent = client.post('/api/auth/sms/send', headers=headers(ctx), json={'phone': '13800138000'}).json()
    next_ctx = client.post('/api/auth/logout', headers=headers(ctx), json={}).json()
    assert next_ctx['identity_version'] != ctx['identity_version']
    old = client.post('/api/auth/sms/verify', headers=headers(next_ctx), json={'phone': '13800138000', 'code': '135790', 'challenge_id': sent['challenge_id']})
    assert old.status_code == 400
    pending, _ = verify(client, next_ctx, '13900139000')
    with closing(connect_db(path)) as db:
        assert db.execute('SELECT expires_at FROM auth_sessions').fetchone()[0] - auth.time.time() <= 600
    account = client.post('/api/auth/claim-guest', headers=headers(pending), json={}).json()
    assert account['state'] == 'authenticated'
    with closing(connect_db(path)) as db:
        assert db.execute('SELECT expires_at FROM auth_sessions').fetchone()[0] - auth.time.time() > 29 * 86400


@pytest.mark.parametrize('finish', ['skip-migration', 'claim-guest'])
def test_delayed_guest_refresh_cannot_replace_login_cookies(api, finish):
    client, _, _, _ = api
    guest = context(client)
    old_cookies = dict(client.cookies)
    pending, _ = verify(client, guest)
    account = client.post('/api/auth/' + finish, headers=headers(pending), json={}).json()
    with TestClient(app, base_url=ORIGIN, cookies=old_cookies) as queued:
        late = queued.get('/api/auth/session', headers={'X-Device-ID': A})
        client.cookies.update(late.cookies)
    assert client.get('/api/profile', headers=headers(account)).status_code == 200
    assert 'set-cookie' not in late.headers
    assert 'set-cookie' not in client.get('/api/auth/session', headers={'X-Device-ID': A}).headers


def test_reset_with_missing_device_proof_revokes_original_token(api):
    client, _, _, auth = api
    pending, _ = verify(client, context(client))
    account = client.post('/api/auth/claim-guest', headers=headers(pending), json={}).json()
    original = dict(client.cookies)
    client.cookies.delete(auth.ANCHOR_COOKIE)
    reset = {'X-Device-ID': A, 'X-Auth-Reset': '1', 'Origin': ORIGIN}
    assert client.post('/api/auth/logout', headers=reset, json={}).status_code == 200
    with TestClient(app, base_url=ORIGIN, cookies=original) as stale:
        assert stale.get('/api/profile', headers=headers(account)).status_code == 401


@pytest.mark.parametrize('previous', ['sent', 'unknown'])
def test_resend_invalidates_old_challenge_across_browsers(api, previous):
    client, path, calls, _ = api
    phone = '13800138000'
    guest = context(client)
    first = client.post('/api/auth/sms/send', headers=headers(guest), json={'phone': phone}).json()
    with closing(connect_db(path)) as db, db:
        db.execute('UPDATE auth_sms_challenges SET state=?,created_at=created_at-61', (previous,))
    with TestClient(app, base_url=ORIGIN) as second:
        latest, _ = verify(second, context(second, B), phone)
        assert latest['state'] == 'pending'
    stale = client.post('/api/auth/sms/verify', headers=headers(guest),
                        json={'phone': phone, 'challenge_id': first['challenge_id'], 'code': '135790'})
    assert stale.status_code == 410
    assert len(calls) == 2
    with closing(connect_db(path)) as db:
        assert db.execute('SELECT count(*) FROM auth_sms_challenges').fetchone()[0] == 2
        assert db.execute('SELECT count(*) FROM auth_sessions').fetchone()[0] == 1


@pytest.mark.parametrize('phase', ['verifying', 'sending'])
def test_inflight_challenge_blocks_resend_until_expired(api, phase):
    client, path, calls, _ = api
    guest = context(client)
    body = {'phone': '13800138000'}
    assert client.post('/api/auth/sms/send', headers=headers(guest), json=body).status_code == 200
    with closing(connect_db(path)) as db, db:
        db.execute('UPDATE auth_sms_challenges SET state=?,created_at=created_at-61', (phase,))
    with TestClient(app, base_url=ORIGIN) as second:
        other = headers(context(second, B))
        assert second.post('/api/auth/sms/send', headers=other, json=body).status_code == 409
        assert len(calls) == 1
        with closing(connect_db(path)) as db, db:
            assert db.execute('SELECT count(*) FROM auth_sms_challenges').fetchone()[0] == 1
            db.execute('UPDATE auth_sms_challenges SET expires_at=0')
        assert second.post('/api/auth/sms/send', headers=other, json=body).status_code == 200
