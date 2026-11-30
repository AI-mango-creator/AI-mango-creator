# T24 Implementation Plan

Goal: implement approved real online try-on via Aliyun, retaining private state and bounded spending.
Spec: docs/superpowers/specs/2026-11-28-aliyun-tryon-design.md
Execution: native continuous implementation in codex/t24-aliyun-tryon, existing dependencies. User explicitly approved A5/B4/C8 and online calls <=3/3RMB.

- [x] A5: migration010/provider identity/budget atomic reservation, additive DB checks; RED→GREEN then full test/lint.
- [x] B4: native client/config/preflight/download/versioned prompt, new client tests; RED→GREEN then full test/lint.
- [x] C8: API/provider consent and UI, new integration/frontend tests, verification script and ignored local config; full test/lint/build.
- [x] Isolated real call using official demo images, global canonical budget; browser375px/results/history/errors. Stop after success unless further generation needed; never exceed3.
- [x] Independent review; fix important issues and rerun checks; frozen134 hashes; tasks/changelog/report; retain branch, no GitHub/public deployment.

Review focus: cross-database cap cannot reset; config changes don't reroute old jobs; no repeated generation after timeout; safe result host download; exact provider consent; no sensitive log/bundle; no success without real image.

Final evidence: docs/reports/t24-aliyun-tryon.md. 421 pytest/84 Vitest/lint/build405ms; real2 submissions, second completed, budget1 remains. Browser inspected real result/history and injected GET loading/error plus real empty category; no additional paid UI submission. Final20s-bound client separately fetched same real result with matching hash.
