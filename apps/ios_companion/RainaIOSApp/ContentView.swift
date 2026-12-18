import SwiftUI

/// Pure Standalone RAINA Interface for BOTH iOS 16+ and macOS 13+.
/// Author: Arinde Maurice
///
/// Cross-device PC/Mobile intersection is intentionally deferred to a future release.
/// Right now both iOS and macOS run independently with automatic Online Open-Source Llama + Voice Pipe
/// switching when online and expanded on-device standalone intelligence when offline.
struct ContentView: View {
    @StateObject private var brain = RainaStandaloneBrain()

    @AppStorage("raina.robotID") private var robotID: String = "raina_classic"
    @AppStorage("raina.accentHex") private var accentHex: String = "#22D3EE"

    @State private var draftText: String = ""
    @State private var showSettings: Bool = false

    private let colorPresets: [(name: String, hex: String)] = [
        ("Cyan", "#22D3EE"),
        ("Blue", "#3B82F6"),
        ("Green", "#10B981"),
        ("Gold", "#F59E0B"),
        ("Red", "#EF4444"),
        ("Violet", "#A855F7"),
        ("Pink", "#EC4899")
    ]

    var body: some View {
        VStack(spacing: 10) {
            // Header
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 6) {
                        Circle()
                            .fill(onlinePipeActive ? Color.green : Color(hex: accentHex))
                            .frame(width: 9, height: 9)
                        Text("RAINA")
                            .font(.system(size: 18, weight: .heavy, design: .rounded))
                            .foregroundStyle(.white)
                    }
                    Text(statusSubtitle)
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(Color(white: 0.65))
                }
                Spacer()
                Text(onlinePipeActive ? "ONLINE" : "OFFLINE")
                    .font(.system(size: 10, weight: .bold))
                    .padding(.horizontal, 9)
                    .padding(.vertical, 5)
                    .background(onlinePipeActive ? Color.green.opacity(0.22) : Color(hex: "#10203A"))
                    .foregroundStyle(onlinePipeActive ? Color.green : Color(hex: accentHex))
                    .clipShape(Capsule())
                Button {
                    showSettings = true
                } label: {
                    Label("Settings", systemImage: "slider.horizontal.3")
                        .font(.system(size: 12, weight: .bold))
                        .padding(.horizontal, 11)
                        .padding(.vertical, 7)
                        .background(Color(hex: "#10203A"))
                        .foregroundStyle(Color(hex: accentHex))
                        .clipShape(Capsule())
                }
                .buttonStyle(.plain)
            }

            // 7-Robot Switcher Strip
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    ForEach(RobotStageView.robots, id: \.id) { bot in
                        Button {
                            robotID = bot.id
                        } label: {
                            Text(bot.name)
                                .font(.system(size: 11, weight: .bold))
                                .padding(.horizontal, 11)
                                .padding(.vertical, 6)
                                .background(robotID == bot.id ? Color(hex: accentHex) : Color(hex: "#10203A"))
                                .foregroundStyle(robotID == bot.id ? Color.black : Color.white)
                                .clipShape(Capsule())
                        }
                        .buttonStyle(.plain)
                    }
                }
            }

            // Robot Stage: Tap = Speak Immediately; Long-Press = Settings
            RobotStageView(
                robotID: robotID,
                visualState: brain.visualState,
                accentHex: accentHex,
                onTapSpeak: { brain.toggleVoiceInteraction() },
                onOpenSettings: { showSettings = true }
            )

            // Conversation Log
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 8) {
                        if brain.history.isEmpty {
                            chatBubble(
                                role: "assistant",
                                text: onlinePipeActive
                                    ? "Hey! I'm RAINA in standalone mode with my online open-source Llama & voice pipeline active. Ask me anything or tap my icon to speak."
                                    : "Hey! I'm RAINA running standalone offline on this device. Tap me to talk, learn, code, calculate, set timers, or save memories!"
                            )
                        }
                        ForEach(brain.history) { turn in
                            chatBubble(role: turn.role, text: turn.content)
                                .id(turn.id)
                        }
                    }
                    .padding(10)
                }
                .background(Color(hex: "#0B1629"))
                .clipShape(RoundedRectangle(cornerRadius: 14))
                .onChange(of: brain.history.count) { _ in
                    if let lastID = brain.history.last?.id {
                        withAnimation { proxy.scrollTo(lastID, anchor: .bottom) }
                    }
                }
            }

            // Input Bar
            HStack(spacing: 8) {
                Button {
                    brain.toggleVoiceInteraction()
                } label: {
                    Image(systemName: brain.visualState == "listening" ? "mic.fill" : "mic")
                        .font(.system(size: 16, weight: .bold))
                        .frame(width: 42, height: 42)
                        .background(brain.visualState == "listening" ? Color.red : Color(hex: "#10203A"))
                        .foregroundStyle(.white)
                        .clipShape(RoundedRectangle(cornerRadius: 12))
                }
                .buttonStyle(.plain)

                TextField("Ask RAINA anything...", text: $draftText)
                    .textFieldStyle(.plain)
                    .padding(.horizontal, 12)
                    .frame(height: 42)
                    .background(Color(hex: "#10203A"))
                    .foregroundStyle(.white)
                    .clipShape(RoundedRectangle(cornerRadius: 12))
                    .onSubmit { submitPrompt(draftText) }

                Button {
                    submitPrompt(draftText)
                } label: {
                    Text("Send")
                        .font(.system(size: 13, weight: .bold))
                        .padding(.horizontal, 14)
                        .frame(height: 42)
                        .background(Color(hex: accentHex))
                        .foregroundStyle(.black)
                        .clipShape(RoundedRectangle(cornerRadius: 12))
                }
                .buttonStyle(.plain)
            }
        }
        .padding(12)
        #if os(macOS)
        .frame(minWidth: 460, minHeight: 680)
        #endif
        .background(Color(hex: "#060D19").ignoresSafeArea())
        .sheet(isPresented: $showSettings) {
            settingsSheet
        }
        .onAppear {
            brain.onSpeechRecognized = { recognized in
                submitPrompt(recognized)
            }
        }
    }

    private var onlinePipeActive: Bool {
        brain.isOnline && brain.onlineLlamaEnabled
    }

    private var statusSubtitle: String {
        if onlinePipeActive {
            return "Standalone · Online Llama & Voice · \(brain.configuredStyle)"
        }
        return "Standalone Offline Mode · \(brain.configuredStyle)"
    }

    private func chatBubble(role: String, text: String) -> some View {
        HStack {
            if role == "user" { Spacer() }
            Text(text)
                .font(.system(size: 14))
                .foregroundStyle(.white)
                .padding(.horizontal, 12)
                .padding(.vertical, 9)
                .background(role == "user" ? Color(hex: "#0E3A5D") : Color(hex: "#10203A"))
                .clipShape(RoundedRectangle(cornerRadius: 12))
            if role != "user" { Spacer() }
        }
    }

    private func submitPrompt(_ raw: String) {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        draftText = ""
        brain.appendTurn(role: "user", content: trimmed)

        Task {
            let localReply = await brain.answerStandalone(trimmed)
            await MainActor.run {
                brain.appendTurn(role: "assistant", content: localReply)
                brain.speak(localReply)
            }
        }
    }

    private var settingsSheet: some View {
        NavigationStack {
            Form {
                Section("Online Open-Source Llama & Voice Pipe") {
                    Toggle("Auto Online Llama & Voice Pipe", isOn: $brain.onlineLlamaEnabled)
                    TextField("Optional custom Llama URL (blank = built-in)", text: $brain.customLlamaURL)
                    TextField("Optional model name", text: $brain.customLlamaModel)
                    Text("Last source: \(brain.lastSource)")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }

                Section("Standalone Profile") {
                    TextField("Active User Name", text: $brain.activeUserName)
                    Text("All platforms run independently right now. Cross-device joining is planned for a future release.")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }

                Section("Response Style (8 Modes)") {
                    Toggle("Auto-Select Style by Objective", isOn: $brain.autoStyleEnabled)
                    Picker("Default Style", selection: $brain.configuredStyle) {
                        ForEach(RainaStandaloneBrain.responseStyles, id: \.self) { style in
                            Text(style).tag(style)
                        }
                    }
                }

                Section("Voice & Barge-In") {
                    VStack(alignment: .leading) {
                        Text(String(format: "Speech Speed: %.2f", brain.speechRate))
                        Slider(value: $brain.speechRate, in: 0.38...0.62)
                    }
                    VStack(alignment: .leading) {
                        Text(String(format: "Speech Pitch: %.2f", brain.speechPitch))
                        Slider(value: $brain.speechPitch, in: 0.80...1.25)
                    }
                    Button("Stop Speaking Immediately (Barge-In)") {
                        brain.interruptNow()
                    }
                }

                Section("Appearance & Accent") {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            ForEach(colorPresets, id: \.hex) { preset in
                                Button {
                                    accentHex = preset.hex
                                } label: {
                                    Text(preset.name)
                                        .font(.caption.bold())
                                        .padding(.horizontal, 10)
                                        .padding(.vertical, 6)
                                        .background(Color(hex: preset.hex))
                                        .foregroundStyle(.black)
                                        .clipShape(Capsule())
                                }
                                .buttonStyle(.plain)
                            }
                        }
                    }
                }

                Section("Saved Local Memories (\(brain.memories.count))") {
                    if brain.memories.isEmpty {
                        Text("No memories saved yet. Say 'Remember that ...' to save locally.")
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(brain.memories) { mem in
                            Text(mem.content)
                        }
                        .onDelete { offsets in
                            offsets.map { brain.memories[$0].id }.forEach { brain.deleteMemory(id: $0) }
                        }
                        Button("Clear All Memories", role: .destructive) {
                            brain.clearMemories()
                        }
                    }
                    Button("Clear Chat History", role: .destructive) {
                        brain.clearHistory()
                    }
                }
            }
            .navigationTitle("RAINA Settings")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { showSettings = false }
                }
            }
        }
        #if os(macOS)
        .frame(minWidth: 420, minHeight: 540)
        #endif
        .preferredColorScheme(.dark)
    }
}
