# evidence-ledger (증거원장)

Private iOS app for two Korean home-shopping executives: a trustworthy P&L
system of record + evidence-grounded AI assistant. Every figure is computed
deterministically from the database; every AI answer carries verifiable,
hash-chained evidence; every recommendation is preceded by a recorded prediction
that gets graded against reality.

**Start here:** [docs/superpowers/specs/2026-07-02-evidence-ledger-design.md](docs/superpowers/specs/2026-07-02-evidence-ledger-design.md)
— the approved design (architecture, data model, trust fences, learning loop,
build phases).

사용 설명서: [docs/MANUAL.md](docs/MANUAL.md) — 사용자용 (한국어).

Status: Phase 1 진행 중 — DB 스키마·가져오기 파이프라인 완성 및 검증(테스트 그린), 화면(iOS)은 설계 완료·개발 전.

## Quickstart (local dev)

    brew install supabase/tap/supabase xcodegen && brew install --cask docker
    supabase start                         # local stack
    scripts/seed_users.sh <pw1> <pw2>      # the two accounts
    scripts/ci_local.sh                    # db + import + ios tests
    cd ios/EvidenceLedger && xcodegen generate && open EvidenceLedger.xcodeproj

Status: Phase 1 (foundation) — see docs/superpowers/plans/2026-07-02-phase1-foundation.md
