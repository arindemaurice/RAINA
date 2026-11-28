# Platform Compatibility — RAINA (Author: Arinde Maurice)

`raina-platform::RuntimePlatformDescriptor` detects capabilities at runtime and the agent reports restrictions honestly.

| Platform | Status in this repo | Notes |
|---|---|---|
| Windows 10/11 | **Built & tested** | Full desktop robot, Win32 telemetry, installer, portable zip |
| Linux | Source + `scripts/build-linux.sh`, untested | Wayland restricts global window placement and input injection |
| macOS | Source + `scripts/build-macos.sh`, untested | Requires Accessibility/Microphone/Screen-Recording grants |
| Android | `platform/android/RainaForegroundService.kt` stub, not built | App sandbox; background voice needs a foreground service |
| iOS | `platform/ios/RainaApplePlatformBridge.swift` stub, not built | No cross-app control; limited background execution |

Mobile builds need Flutter, Android SDK / Xcode on appropriate hosts; they were not produced here.
