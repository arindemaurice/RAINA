import Foundation

/// RAINA Stage 7 & 8 macOS / iOS Native Integration Bridge (`Swift`)
/// Author: Arinde Maurice
///
/// Reports Apple TCC Accessibility, Microphone, and iOS sandbox boundaries honestly at runtime.
public final class RainaApplePlatformBridge {
    public static let publisher = "Arinde Maurice"

    public static func runtimeCapabilities() -> [String: Any] {
        #if os(iOS)
        return [
            "platform": "iOS",
            "localMetalInference": true,
            "systemWideProcessControl": false,
            "sandboxNotice": "iOS app sandbox restricts automation to authorised RAINA memory, voice, and Shortcuts intents."
        ]
        #elseif os(macOS)
        return [
            "platform": "macOS",
            "localMetalInference": true,
            "systemWideProcessControl": true,
            "sandboxNotice": "macOS Accessibility (AXUIElement) and Microphone permissions must be granted in System Settings."
        ]
        #else
        return ["platform": "AppleUnknown"]
        #endif
    }
}
