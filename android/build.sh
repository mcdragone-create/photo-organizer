#!/bin/bash
# 사용법: KEYSTORE=경로 KEYPASS=암호 SDK=경로 ./build.sh
set -e; cd "$(dirname "$0")"; B=$SDK/build-tools/35.0.0; P=$SDK/platforms/android-35/android.jar; rm -rf out; mkdir -p out/c
$B/aapt2 compile --dir res -o out/r.zip
$B/aapt2 link $DEBUG -I $P --manifest AndroidManifest.xml -A assets --min-sdk-version 30 --target-sdk-version 35 --version-code ${VC:-1} --version-name ${VN:-1.0} -0 bin -o out/a.apk out/r.zip
javac -nowarn --release 17 -cp $P -d out/c $(find src -name '*.java')
$B/d8 --release --min-api 30 --lib $P --output out $(find out/c -name '*.class')
(cd out && zip -qj a.apk classes.dex)
$B/zipalign -f -p 4 out/a.apk out/b.apk
$B/apksigner sign --ks "$KEYSTORE" --ks-pass env:KEYPASS --key-pass env:KEYPASS --out out/photo-manager.apk out/b.apk
$B/apksigner verify --print-certs out/photo-manager.apk | head -2; ls -la out/photo-manager.apk
