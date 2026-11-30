ALTER TABLE tryon_jobs ADD COLUMN provider_version TEXT NOT NULL DEFAULT 'fashn.tryon-v1.6';
ALTER TABLE tryon_jobs ADD COLUMN provider_base_url TEXT NOT NULL DEFAULT '';
CREATE TABLE IF NOT EXISTS tryon_provider_budgets (id TEXT PRIMARY KEY, spent INTEGER NOT NULL CHECK(spent BETWEEN 0 AND 3), unit_fen INTEGER NOT NULL CHECK(unit_fen=20), limit_fen INTEGER NOT NULL CHECK(limit_fen=300), sources TEXT NOT NULL CHECK(json_valid(sources)));
