#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/db_test.sh
scripts/import_test.sh
if [ -d ios/EvidenceLedger/EvidenceLedger.xcodeproj ]; then
  xcodebuild -project ios/EvidenceLedger/EvidenceLedger.xcodeproj \
    -scheme EvidenceLedger \
    -destination "platform=iOS Simulator,name=${SIM_DEVICE:-iPhone 17}" \
    test | tail -20
else
  echo "ios project not generated yet — skipping (Task 15 adds it)"
fi
