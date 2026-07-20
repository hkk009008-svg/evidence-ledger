#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/db_test.sh
scripts/import_test.sh
