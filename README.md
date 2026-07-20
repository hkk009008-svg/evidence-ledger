# evidence-ledger (증거원장)

Private system for two Korean home-shopping executives: a trustworthy P&L
system of record and a Windows PWA for the bounded PPL-offer workflow. Every
figure is computed deterministically from the database; every AI answer carries
verifiable, hash-chained evidence; every recommendation is preceded by a
recorded prediction that gets graded against reality.

**Archived source:** `ios/EvidenceLedger/` is retained as unsupported historical
reference code. It is not built, tested, supported, shipped, or included in
beta/release acceptance, and current database compatibility is not asserted.

**Start here:** [docs/superpowers/specs/2026-07-02-evidence-ledger-design.md](docs/superpowers/specs/2026-07-02-evidence-ledger-design.md)
— the approved design (architecture, data model, trust fences, learning loop,
build phases).

사용 설명서: [docs/MANUAL.md](docs/MANUAL.md) — 사용자용 (한국어).

Status: DB 스키마·가져오기 파이프라인은 현재 검증 대상이며, 활성 사용자 화면과 베타 대상은 Windows PWA입니다. `ios/EvidenceLedger/`는 지원하지 않는 보관용 참고 코드입니다.

**Planned next slice (not available yet):** a human-owned `direct_sales` PPL
offer comparison workflow delivered as an installable, internet-required
Windows PWA. The binding designs are
[docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md](docs/superpowers/specs/2026-07-17-ppl-offer-decision-engine-design.md) and
[docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md](docs/superpowers/specs/2026-07-17-ppl-offer-windows-pwa-design.md),
and the frozen transport contract is
[docs/domain/ppl-offer-api-v1.md](docs/domain/ppl-offer-api-v1.md). Formula,
risk/action, timezone, rounding, package-allocation, and initial-file-format
behavior remains fail-closed until the owners record the batched rulings. This
milestone has no provider, network acquisition, scraping, probability, or
autonomous-purchase path. Broader chat/learning phases are deferred, not removed.

The PWA is not implemented or deployed yet. A later, separately authorized
activation task must choose an HTTPS host, configure managed authentication,
and verify installation on the physical Windows laptop. Local implementation
GO will not authorize deployment, push, or merge.

## Quickstart (local dev)

    brew install supabase/tap/supabase && brew install --cask docker
    supabase start                         # local stack
    scripts/seed_users.sh <pw1> <pw2>      # the two accounts
    scripts/ci_local.sh                    # db + import verification only

Status: Phase 1 (foundation) — see docs/superpowers/plans/2026-07-02-phase1-foundation.md
