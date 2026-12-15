#!/usr/bin/env bash
# Dependency-free APK build with official Android SDK tools (no network or game downloads).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
: "${sdk:?请先设置 ANDROID_HOME 或 ANDROID_SDK_ROOT}"
: "${JAVA_HOME:?请先设置 JAVA_HOME，使用 JDK 17 或 21}"
bt="$sdk/build-tools/35.0.0"; platform="$sdk/platforms/android-35/android.jar"
out="$root/out"; work="$out/build-debug"
mkdir -p "$out"
rm -rf "$work"; mkdir -p "$work/classes" "$work/dex"
export PATH="$JAVA_HOME/bin:$PATH"
for tool in aapt2 d8 zipalign apksigner; do test -x "$bt/$tool" || { echo "缺少 Android Build Tools 35.0.0: $tool" >&2; exit 1; }; done
test -f "$platform"
python3 - "$root/app/src/main/AndroidManifest.xml" "$work/AndroidManifest.xml" <<'PY'
from pathlib import Path
import sys
a,b=map(Path,sys.argv[1:])
b.write_text(a.read_text().replace('<manifest ', '<manifest package="com.ecojust.tvplay" ',1))
PY
"$bt/aapt2" compile --dir "$root/app/src/main/res" -o "$work/res.zip"
"$bt/aapt2" link -I "$platform" --manifest "$work/AndroidManifest.xml" -A "$root/app/src/main/assets" \
  --min-sdk-version 26 --target-sdk-version 34 --version-code 1 --version-name 0.1.0 \
  -o "$work/base.apk" "$work/res.zip"
find "$root/app/src/main/java" -name '*.java' > "$work/sources.txt"
# Quote @file paths in case the checkout path contains a space.
python3 - "$work/sources.txt" <<'PY'
from pathlib import Path
import sys
f=Path(sys.argv[1])
f.write_text(''.join('"'+s.replace('\\','\\\\').replace('"','\\"')+'"\n' for s in f.read_text().splitlines()))
PY
javac --release 17 -encoding UTF-8 -classpath "$platform" -d "$work/classes" @"$work/sources.txt"
jar cf "$work/classes.jar" -C "$work/classes" .
"$bt/d8" --min-api 26 --lib "$platform" --output "$work/dex" "$work/classes.jar"
python3 - "$work" <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys
work=Path(sys.argv[1])
with ZipFile(work/'base.apk','a',compression=ZIP_DEFLATED) as apk:
    for p in sorted((work/'dex').glob('classes*.dex')): apk.write(p,p.name)
PY
"$bt/zipalign" -f 4 "$work/base.apk" "$work/aligned.apk"
signing="${TV_DEBUG_KEYSTORE:-$out/debug.keystore}"
if [ ! -f "$signing" ]; then
  keytool -genkeypair -keystore "$signing" -storepass android -alias androiddebugkey -keypass android -dname "CN=Android Debug,O=TV Play Station,C=US" -keyalg RSA -keysize 2048 -validity 10000
fi
"$bt/apksigner" sign --ks "$signing" --ks-pass pass:android --key-pass pass:android \
  --out "$out/TV-Play-Station-debug.apk" "$work/aligned.apk"
"$bt/apksigner" verify "$out/TV-Play-Station-debug.apk"
echo "$out/TV-Play-Station-debug.apk"
