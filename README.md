# evidence-ledger (증거원장)

Private home-shopping decision system operated through one owner account, one
persistent authenticated session, one laptop, and one program. Two people may
share the laptop and operating process, but they are not separate product
personas. The system combines a trustworthy P&L record with a local Windows
owner center; every accepted figure is derived deterministically from the
database and every import is bound to hash-chained evidence.

**Archived source:** `ios/EvidenceLedger/` is retained as unsupported historical
reference code. It is not built, tested, supported, shipped, or included in
beta/release acceptance, and current database compatibility is not asserted.

**Start here:** [docs/superpowers/specs/2026-07-02-evidence-ledger-design.md](docs/superpowers/specs/2026-07-02-evidence-ledger-design.md)
— the approved design (architecture, data model, trust fences, learning loop,
build phases).

사용 설명서: [docs/MANUAL.md](docs/MANUAL.md) — 사용자용 (한국어).

Status: DB 스키마·가져오기 파이프라인은 현재 검증 대상이며, 활성 사용자 화면과 베타 대상은 Windows PWA입니다. `ios/EvidenceLedger/`는 지원하지 않는 보관용 참고 코드입니다.

**Local implementation (not deployed):** the protected owner-settings API,
strict web adapter, one-session auth/recovery controller, Korean `필요 정보`
page, server-side draft/review/history flow, and synthetic Playwright coverage
now exist. The broader product-first selling-package workflow remains bounded
by the binding designs
[docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md](docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md) and
[docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md](docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md),
and the frozen transport contracts
[docs/domain/ppl-offer-api-v1.md](docs/domain/ppl-offer-api-v1.md),
[docs/domain/selling-package-api-v1.md](docs/domain/selling-package-api-v1.md),
and [docs/domain/owner-settings-api-v1.md](docs/domain/owner-settings-api-v1.md).
Private rates and limits still begin unanswered; `아직 모름` stores no value,
and only an explicitly reviewed complete draft can request `manual_only`
activation. This milestone has no provider, scraping, autonomous-purchase, or
booking path. Broader chat/learning phases are deferred, not removed.

The source is implemented locally but is not deployed or physically installed.
No managed authentication, real owner values, runtime policy activation, or
Windows availability is claimed. Each requires a later, separately authorized
effect; local verification grants no deployment, publication, or integration.

## Quickstart (local dev)

    brew install supabase/tap/supabase && brew install --cask docker
    supabase start                         # local stack
    # Legacy synthetic/development compatibility only; not the selected setup:
    scripts/seed_users.sh <pw1> <pw2>
    scripts/ci_local.sh                    # db + import verification only

For the already-provisioned local web toolchain, `cd web && npm run test:e2e`
runs the synthetic loopback-only owner-center browser contract. It installs
nothing and uses no real owner or business data.

Status: Phase 1 (foundation) — see docs/superpowers/plans/2026-07-02-phase1-foundation.md
