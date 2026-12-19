# WinShoo Android app (WebView wrapper for https://www.winshoo.ir)

Package `ir.winshoo.app`. Sources: `AndroidManifest.xml`, `src/`, `res/`. Built APK: `/app/winshoo.apk` (served by the server as a download).
The signing keystore is NOT in this repo (kept privately by the owner). Store updates must be signed with the same key and a higher versionCode.

Build (Ubuntu: `apt install aapt zipalign apksigner dalvik-exchange android-sdk-platform-23 openjdk-17-jdk`):
```
J=/usr/lib/android-sdk/platforms/android-23/android.jar
mkdir -p gen obj bin
aapt package -f -m -J gen -M AndroidManifest.xml -S res -I $J
javac --release 8 -classpath $J -d obj src/ir/winshoo/app/MainActivity.java gen/ir/winshoo/app/R.java
dalvik-exchange --dex --output=bin/classes.dex obj
aapt package -f -M AndroidManifest.xml -S res -I $J -F bin/unsigned.apk
(cd bin && aapt add unsigned.apk classes.dex && zipalign -f 4 unsigned.apk aligned.apk)
apksigner sign --ks winshoo-release.jks --ks-key-alias winshoo --out bin/winshoo.apk bin/aligned.apk
```
Features: site stays in-app, other links open outside; photo picker for uploads; camera permission for QR scan (only for winshoo.ir); back button = page back, exit confirm; offline page; user agent contains `WinShooApp/1.0` (the #app page hides the download button inside the app).

## Two builds (v1.1.0+)
`./build.sh site` → APK for direct download from the site (card-to-card payment).
`./build.sh bazaar` → APK for Cafe Bazaar: adds window.WinShooBazaar (Bazaar in-app billing, products sub_1m / sub_6m / sub_12m, developerPayload = host id) and the PAY_THROUGH_BAZAAR permission. User agent ends with " Bazaar".
Then sign each with apksigner (same keystore). Server checks purchases at POST /api/bazaar with env BAZAAR_RSA (RSA key from the Bazaar panel's in-app payment page).
