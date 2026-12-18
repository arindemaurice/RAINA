import SwiftUI
#if canImport(UIKit)
import UIKit
#elseif canImport(AppKit)
import AppKit
#endif

/// Renders all 7 RAINA Robot Chassis Variants and 7 Smooth Visual States on BOTH iOS and macOS.
/// Author: Arinde Maurice
struct RobotStageView: View {
    let robotID: String
    let visualState: String
    let accentHex: String
    let onTapSpeak: () -> Void
    let onOpenSettings: () -> Void

    @State private var floatUp = false

    static let robots: [(id: String, name: String, asset: String)] = [
        ("raina_classic", "RAINA Classic", "raina_stand"),
        ("astra_hover_pod", "RAINA Hover-Pod", "photo_hover_pod"),
        ("aero_bipedal", "RAINA Bipedal", "photo_bipedal"),
        ("cyber_analyst", "RAINA Analyst", "photo_analyst"),
        ("vector_hover_pod", "Vector Pod", "raina_sit"),
        ("vector_bipedal", "Vector Bipedal", "raina_walk_a"),
        ("vector_analyst", "Vector Analyst", "raina_think")
    ]

    private var stateGlowColor: Color {
        switch visualState {
        case "listening":   return Color(red: 0.22, green: 0.74, blue: 0.97)
        case "thinking":    return Color(red: 0.66, green: 0.33, blue: 0.97)
        case "speaking":    return Color(red: 0.13, green: 0.83, blue: 0.93)
        case "executing":   return Color(red: 0.20, green: 0.83, blue: 0.60)
        case "interrupted": return Color(red: 0.98, green: 0.75, blue: 0.14)
        case "error":       return Color(red: 0.97, green: 0.44, blue: 0.44)
        default:            return Color(hex: accentHex)
        }
    }

    private var activeSpriteName: String {
        if robotID == "raina_classic" {
            switch visualState {
            case "thinking": return "raina_think"
            case "speaking", "executing": return "raina_walk_a"
            default: return "raina_stand"
            }
        }
        return Self.robots.first(where: { $0.id == robotID })?.asset ?? "raina_stand"
    }

    @ViewBuilder
    private func spriteImage(_ name: String) -> some View {
        #if canImport(UIKit)
        if let img = UIImage(named: name) ?? Bundle.main.path(forResource: name, ofType: "png").flatMap({ UIImage(contentsOfFile: $0) }) {
            Image(uiImage: img).resizable().scaledToFit()
        } else {
            Image(systemName: "sparkles").resizable().scaledToFit().foregroundStyle(stateGlowColor)
        }
        #elseif canImport(AppKit)
        if let img = NSImage(named: name) ?? Bundle.main.path(forResource: name, ofType: "png").flatMap({ NSImage(contentsOfFile: $0) }) {
            Image(nsImage: img).resizable().scaledToFit()
        } else {
            Image(systemName: "sparkles").resizable().scaledToFit().foregroundStyle(stateGlowColor)
        }
        #else
        Image(systemName: "sparkles").resizable().scaledToFit().foregroundStyle(stateGlowColor)
        #endif
    }

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 20)
                .fill(
                    RadialGradient(
                        colors: [stateGlowColor.opacity(0.24), Color(hex: "#0B1629")],
                        center: .center,
                        startRadius: 12,
                        endRadius: 170
                    )
                )
                .overlay(
                    RoundedRectangle(cornerRadius: 20)
                        .stroke(stateGlowColor.opacity(0.55), lineWidth: 1.3)
                )

            VStack(spacing: 8) {
                ZStack {
                    Circle()
                        .stroke(stateGlowColor.opacity(visualState == "idle" ? 0.25 : 0.75), lineWidth: visualState == "listening" ? 3.5 : 1.5)
                        .frame(width: 158, height: 158)
                        .scaleEffect(floatUp ? 1.04 : 0.96)

                    spriteImage(activeSpriteName)
                        .frame(width: 138, height: 138)
                        .shadow(color: stateGlowColor.opacity(0.65), radius: 14)
                        .offset(y: floatUp ? -5 : 5)
                }

                Text(visualState.uppercased() + " · TAP TO SPEAK")
                    .font(.system(size: 11, weight: .bold, design: .rounded))
                    .foregroundStyle(stateGlowColor)
            }
            .padding(.vertical, 10)
        }
        .frame(height: 205)
        .contentShape(Rectangle())
        .onTapGesture { onTapSpeak() }
        .onLongPressGesture(minimumDuration: 0.45) { onOpenSettings() }
        .onAppear {
            withAnimation(.easeInOut(duration: 1.8).repeatForever(autoreverses: true)) {
                floatUp = true
            }
        }
    }
}

extension Color {
    init(hex: String) {
        let cleaned = hex.trimmingCharacters(in: CharacterSet.alphanumerics.inverted)
        var val: UInt64 = 0
        Scanner(string: cleaned).scanHexInt64(&val)
        let r = Double((val >> 16) & 0xFF) / 255.0
        let g = Double((val >> 8) & 0xFF) / 255.0
        let b = Double(val & 0xFF) / 255.0
        self.init(red: r, green: g, blue: b)
    }
}
