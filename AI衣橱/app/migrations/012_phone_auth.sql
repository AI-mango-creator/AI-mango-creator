CREATE TABLE IF NOT EXISTS auth_accounts (
 id TEXT PRIMARY KEY, phone_hmac TEXT NOT NULL UNIQUE, phone_masked TEXT NOT NULL,
 owner_id TEXT UNIQUE, created_at REAL NOT NULL, sources TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS auth_sessions (
 token_hash TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES auth_accounts(id), guest_id TEXT NOT NULL,
 browser_hash TEXT NOT NULL, anchor_hash TEXT NOT NULL, csrf TEXT NOT NULL, version TEXT NOT NULL, expires_at REAL NOT NULL,
 revoked INTEGER NOT NULL DEFAULT 0, sources TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS auth_sms_challenges (
 id TEXT PRIMARY KEY, phone_hmac TEXT NOT NULL, guest_id TEXT NOT NULL, guest_hash TEXT NOT NULL, browser_hash TEXT NOT NULL,
 ip_hash TEXT NOT NULL, budget_id TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL, sources TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS auth_sms_phone_time ON auth_sms_challenges(phone_hmac,created_at);
CREATE INDEX IF NOT EXISTS auth_sms_ip_time ON auth_sms_challenges(ip_hash,created_at);
CREATE TABLE IF NOT EXISTS auth_device_quotas (
 anchor_hash TEXT NOT NULL, day TEXT NOT NULL, recognition INTEGER NOT NULL DEFAULT 0,
 composition INTEGER NOT NULL DEFAULT 0, tryon INTEGER NOT NULL DEFAULT 0, points_claimed INTEGER NOT NULL DEFAULT 0,
 sources TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(anchor_hash,day)
);
