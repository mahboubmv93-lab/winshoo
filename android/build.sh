#!/bin/bash
# usage: build.sh site|bazaar  -> bin/winshoo-<flavor>.apk (unsigned aligned)
set -e
F=$1; J=/usr/lib/android-sdk/platforms/android-23/android.jar; VER=1.1.0; CODE=2
B=$([ "$F" = bazaar ] && echo true || echo false)
rm -rf gen obj build-$F && mkdir -p gen/ir/winshoo/app obj build-$F
printf 'package ir.winshoo.app;\npublic final class BuildConfig { public static final boolean BAZAAR = %s; public static final String VERSION = "%s"; }\n' $B $VER > gen/ir/winshoo/app/BuildConfig.java
sed -e "s/android:versionCode=\"[0-9]*\"/android:versionCode=\"$CODE\"/" -e "s/android:versionName=\"[^\"]*\"/android:versionName=\"$VER\"/" AndroidManifest.xml > build-$F/AndroidManifest.xml
if [ "$F" = bazaar ]; then
  sed -i 's#<uses-permission android:name="android.permission.CAMERA"/>#<uses-permission android:name="android.permission.CAMERA"/>\n    <uses-permission android:name="com.farsitel.bazaar.permission.PAY_THROUGH_BAZAAR"/>\n    <queries><package android:name="com.farsitel.bazaar"/><intent><action android:name="ir.cafebazaar.pardakht.InAppBillingService.BIND"/></intent></queries>#' build-$F/AndroidManifest.xml
fi
aapt package -f -m -J gen -M build-$F/AndroidManifest.xml -S res -I $J
javac --release 8 -nowarn -classpath $J -d obj src/ir/winshoo/app/*.java gen/ir/winshoo/app/*.java 2>&1 | grep -v "Picked up\|^warning\|^Note\|^[0-9] warning" || true
dalvik-exchange --dex --output=build-$F/classes.dex obj 2>&1 | grep -v "Picked up" || true
aapt package -f -M build-$F/AndroidManifest.xml -S res -I $J -F build-$F/unsigned.apk
(cd build-$F && aapt add unsigned.apk classes.dex >/dev/null && zipalign -f 4 unsigned.apk aligned.apk)
