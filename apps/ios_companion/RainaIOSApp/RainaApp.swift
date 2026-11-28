import SwiftUI
import UserNotifications

/// RAINA Standalone iOS Assistant + Shared-Wi-Fi Desktop Companion
/// Author: Arinde Maurice
@main
struct RainaApp: App {
    init() {
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge]) { _, _ in }
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .preferredColorScheme(.dark)
        }
    }
}
