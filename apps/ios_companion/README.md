# RAINA Standalone iOS App + Shared-Wi-Fi Sync

**RAINA** on iOS works **100% standalone offline** right on your iPhone or iPad (voice interaction with barge-in, 8 conversational response styles, local teaching/coding/troubleshooting intelligence, math, timers, device diagnostics, and persistent local memories) and **automatically connects to RAINA Desktop ONLY when both devices share the same Wi-Fi or local hotspot**.

---

## Option A — Native SwiftUI `.ipa` (AltStore / SideStore / Sideloadly / Xcode)

1. **Prebuilt via GitHub Actions (`macos-latest`):**
   - Every push to `main` runs [`.github/workflows/build-ios.yml`](../../.github/workflows/build-ios.yml) and publishes `RAINA-iOS-1.0.0-Unsigned.ipa` under **GitHub → Actions → Build Standalone RAINA iOS (.ipa)**.
   - Install onto any iPhone using **AltStore**, **SideStore**, or **Sideloadly** (signs automatically with your free Apple ID).
2. **Build locally on a Mac:**
   ```bash
   cd apps/ios_companion
   brew install xcodegen
   xcodegen generate
   open RAINA.xcodeproj
   ```

---

## Option B — Instant Offline iPhone Home-Screen App (No Mac Needed)

1. **Direct Standalone File:** Send `dist/ios/RAINA-iOS-Standalone.html` to your iPhone via AirDrop, Files, or email and open it in Safari, **or**
2. **One-Time Shared-Wi-Fi Install:** While your iPhone and PC are on the same Wi-Fi once, open `http://<YOUR-PC-WIFI-IP>:8765` in Safari and tap **Share → Add to Home Screen**.
   - RAINA's offline Service Worker (`/sw.js`) caches 100% of RAINA onto your iPhone so she launches full-screen and works **completely standalone offline anywhere**—and automatically links to your PC whenever you return to shared Wi-Fi!
