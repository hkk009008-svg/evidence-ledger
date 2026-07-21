#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/db_test.sh
scripts/import_test.sh
npm --prefix web run test
npm --prefix web run typecheck
npm --prefix web run build:ci
npm --prefix web run test:e2e
