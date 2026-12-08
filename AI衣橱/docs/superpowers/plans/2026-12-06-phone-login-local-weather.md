# Phone Login and Local Weather Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development for independent weather/SMS tasks and controller integration; task steps use checkbox tracking.

**Goal:** Implement real phone authentication, explicit existing-data binding, and consent-based local weather on the existing app.

**Architecture:** Existing FastAPI/SQLite retains canonical owner UUIDs and photos. Server sessions resolve account owners and revoke anonymous access to claimed spaces; signed browser contexts and identity versions protect transitions. Weather reuses the existing provider with POST coordinates, current conditions and a cancellable location hook. SMS uses the configured ECS role via IMDSv2.

**Tech Stack:** Python/FastAPI, SQLite, httpx2, React/TypeScript/Vite; no new runtime dependencies.

**Spec:** `docs/superpowers/specs/2026-12-06-phone-login-local-weather-design.md` and its inherited T29 design.

## Global Constraints

- Existing data and global AI budgets remain intact; no live SMS until explicit fee authorization. Existing SMS config defaults disabled / limit 0.
- Work on the existing codex feature branch; preserve preexisting dirty docs/backlog.md. Do not introduce AGENTS constraints revoked by the user.
- New migrations start at 012. No session tokens, raw phones, codes or cloud credentials in front-end storage, logs, URLs or Git.
- User approved execution; resolve routine implementation decisions without another approval round.

## Review Focus

- Old guest UUID and queued operations cannot read/write a claimed account after binding.
- Different cookies in another tab cannot submit a previous identity's requests.
- Duplicate/expired/failed SMS verification cannot create sessions; sending timeout retains budget.
- Login/logout/account switching cannot replenish daily AI or points allowances.
- Denied/slow GPS cannot overwrite a manually chosen place or fabricate current conditions.

### Task 1: Local weather (independent)

**Files:** weather service/router/models; web weatherApi, geolocation, useLocalWeather, Home/Weather; focused tests and weather CSS.

**Interfaces:** `useLocalWeather()` returns weather, selectPlace, selectDate, refresh, locate, locationStatus, locationError. `WeatherState.city` accepts manual city or coordinate place; optional current conditions preserve older fixtures. Home/Weather accept optional onLocate, locating, locationError props.

- [x] Write failing tests for current conditions, POST validation, rounded coordinates, rejection/timeout, cancellation and stale GPS.
- [x] Implement current fields, source validation and approximate-location POST; no raw coordinate logs or persistence.
- [x] Implement reusable location/weather hook, granted-only automatic lookup, foreground/15min refresh, no hidden-page polling, manual selection fallback.
- [x] Run weather backend/frontend tests, typecheck; review diff.

### Task 2: SMS provider (independent)

**Files:** `app/services/sms.py`, `app/tests/test_sms.py`.

**Interfaces:** `configuration(path: Path)->dict`; `send(phone: str, out_id: str, path: Path)->None`; `verify(phone: str, code: str, out_id: str, path: Path)->bool`. Raises HTTPException with sanitized Chinese detail. Reads path.parent/sms-auth.json or explicit env override. Config supports ram_role/sign_name/template_code/enabled/send_limit. No actual SMS in tests.

- [x] Write failing protocol tests for IMDSv2, ACS3 signature/STS, strict PASS, timeout/no retries, disabled/missing config.
- [x] Implement fixed-host HTTPS PNVS requests, 6-digit generated code/5min expiry, ReturnVerifyCode false and AutoRetry 0.
- [x] Run focused tests; review fixed-host/credential isolation.

### Task 3: Authentication, binding, quotas and UI (controller)

**Files:** new `app/auth_models.py`, `app/services/auth.py`, `app/services/auth_quota.py`, `app/routers/auth.py`, `app/migrations/012_phone_auth.sql`; update main, db, personal service and tests; web auth API/context/Login, deviceId and all response boundaries, App/My/Settings integration.

**Interfaces:** GET /api/auth/session; POST /sms/send, /sms/verify, /claim-guest, /skip-migration, /logout; GET /migration-preview. Session response includes state guest/pending/authenticated, canonical owner UUID, opaque identity version, csrf, masked phone and SMS availability. Business headers carry X-Identity-Version; authenticated writes carry X-CSRF-Token. Bootstrap endpoint exempt from identity-version matching.

- [x] Write failing tests for account/guest isolation, CSRF/Origin, expiry/logout, raw UUID blockade, duplicate verification/claim, correct data binding and identity conflicts.
- [x] Add schema/models, private key file and HMAC browser contexts, server session digests and challenge/limit/budget transactions. Send reserves before provider call; verify consumes exactly once.
- [x] Integrate identity middleware using the overridable database_path, lock all same-owner HTTP requests and recheck under lock, resolve pending restrictions and revoked sessions without guest fallback.
- [x] Add persistent signed browser anchor and atomic quota/points checks; test account switching/claim/clear keeps the existing budget and counters.
- [x] Implement in-memory auth context, checked response boundaries, bootstrap before private loads, focus/storage-event reconciliation, forced remount and explicit migration choice.
- [x] Integrate weather hook; add login entry and logout/identity status; update privacy copy.
- [x] Run complete tests, lint, production build and isolated browser flows; obtain independent whole-change review and fix findings.
- [x] Back up cloud source/database, deploy incrementally with SMS disabled, verify data/budget preservation and public HTTPS.
- [ ] Request fixed live SMS testing allowance only after code is reviewable; complete real phone and location verification when authorized.

Deployment evidence: docs/reports/t36-phone-login-local-weather.md. User authorized paid SMS with no monetary ceiling; enabled only a fixed initial 5-message trial. Public send button verified enabled. User phone and GPS checks remain pending; no messages sent by the setup commands.
