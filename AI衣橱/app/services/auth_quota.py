"""Same-browser shadow counters; never add these to global provider usage totals."""
from contextvars import ContextVar

from fastapi import HTTPException

anchor_context = ContextVar('auth_quota_anchor', default=None)


def seed(db, path, anchor, owner, day):
    from app.db import quota_key
    key = quota_key(path, owner)
    quota = db.execute('SELECT recognition,composition FROM daily_quotas WHERE owner_hash=? AND day=?', (key, day)).fetchone()
    trial = db.execute('SELECT tryon FROM tryon_daily_quotas WHERE owner_hash=? AND day=?', (key, day)).fetchone()
    points = db.execute('SELECT 1 FROM point_daily_claims WHERE owner_hash=? AND day=?', (key, day)).fetchone()
    if not quota and not trial and not points:
        return
    db.execute('INSERT INTO auth_device_quotas(anchor_hash,day,recognition,composition,tryon,points_claimed) VALUES (?,?,?,?,?,?) '
               'ON CONFLICT(anchor_hash,day) DO UPDATE SET recognition=max(recognition,excluded.recognition),'
               'composition=max(composition,excluded.composition),tryon=max(tryon,excluded.tryon),points_claimed=max(points_claimed,excluded.points_claimed)',
               (anchor, day, quota['recognition'] if quota else 0, quota['composition'] if quota else 0,
                trial['tryon'] if trial else 0, int(bool(points))))


def reserve(db, day, ability):
    anchor = anchor_context.get()
    if not anchor:
        return
    limit = {'recognition': 20, 'composition': 30, 'tryon': 3}[ability]
    db.execute('INSERT INTO auth_device_quotas(anchor_hash,day) VALUES (?,?) ON CONFLICT DO NOTHING', (anchor, day))
    if db.execute(f'UPDATE auth_device_quotas SET {ability}={ability}+1 WHERE anchor_hash=? AND day=? AND {ability}<?', (anchor, day, limit)).rowcount != 1:
        raise HTTPException(429, '本设备今日此项AI额度已用完，请明天再试。')


def claim_points(db, day):
    anchor = anchor_context.get()
    if not anchor:
        return True
    db.execute('INSERT INTO auth_device_quotas(anchor_hash,day) VALUES (?,?) ON CONFLICT DO NOTHING', (anchor, day))
    return db.execute('UPDATE auth_device_quotas SET points_claimed=1 WHERE anchor_hash=? AND day=? AND points_claimed=0', (anchor, day)).rowcount == 1
