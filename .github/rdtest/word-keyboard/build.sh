#!/usr/bin/env bash
# TEST ONLY. Builds the word keyboard with the Android tools that are already on the runner. The signing key is made here and thrown away.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$1; mkdir -p "$OUT/classes"
TOOLS=$ANDROID_HOME/build-tools/$(ls "$ANDROID_HOME/build-tools" | sort -V | tail -1); JAR=$ANDROID_HOME/platforms/android-34/android.jar
[ -f "$JAR" ] || JAR=$(ls -d "$ANDROID_HOME"/platforms/android-*/android.jar | sort -V | tail -1)
"$TOOLS/aapt2" compile --dir "$HERE/res" -o "$OUT/res.zip"
"$TOOLS/aapt2" link -I "$JAR" --manifest "$HERE/AndroidManifest.xml" -o "$OUT/plain.apk" "$OUT/res.zip"
javac -nowarn -source 8 -target 8 -cp "$JAR" -d "$OUT/classes" "$HERE/Words.java"
java -cp "$TOOLS/lib/d8.jar" com.android.tools.r8.D8 --min-api 26 --lib "$JAR" --output "$OUT" "$OUT"/classes/test/wordkeyboard/*.class
(cd "$OUT" && jar uf plain.apk classes.dex)
"$TOOLS/zipalign" -f 4 "$OUT/plain.apk" "$OUT/aligned.apk"
export ONCE=$(openssl rand -hex 16)
keytool -genkeypair -keystore "$OUT/once.jks" -storepass:env ONCE -keypass:env ONCE -alias once -keyalg RSA -keysize 2048 -validity 2 -dname CN=test 2>/dev/null
java -jar "$TOOLS/lib/apksigner.jar" sign --ks "$OUT/once.jks" --ks-pass env:ONCE --ks-key-alias once --out "$OUT/words.apk" "$OUT/aligned.apk"
java -jar "$TOOLS/lib/apksigner.jar" verify "$OUT/words.apk" && ls -l "$OUT/words.apk"
