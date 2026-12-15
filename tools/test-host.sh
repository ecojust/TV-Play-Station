#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -n "${JAVA_HOME:-}" ]; then export PATH="$JAVA_HOME/bin:$PATH"; fi
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
javac -encoding UTF-8 -d "$tmp" app/src/main/java/com/ecojust/tvplay/ZipInstaller.java tests/ZipInstallerTest.java
java -cp "$tmp" com.ecojust.tvplay.ZipInstallerTest
node --test tests/bridge.test.mjs
python3 -B tools/tiger/test_import_tiger.py
python3 -B tools/ironline/build-pack.py --help >/dev/null
python3 -B tests/test_package_game.py
