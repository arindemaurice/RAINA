import SwiftUI

/// Main Standalone iOS Interface + Conditional Shared-Wi-Fi PC Sync Bar for RAINA.
/// Author: Arinde Maurice
struct ContentView: View {
    @StateObject private var brain = RainaStandaloneBrain()
    @StateObject private var wifiSync = WifiPeerSync()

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
                            .fill(wifiSync.peer != nil ? Color.green : Color(hex: accentHex))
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
                    }
                }
            }

            // Robot Stage: Tap = Speak/Talk Immediately; Long-Press = Settings
            RobotStageView(
                robotID: robotID,
                visualState: brain.visualState,
                accentHex: accentHex,
                onTapSpeak: { brain.toggleVoiceInteraction() },
                onOpenSettings: { showSettings = true }
            )

            // Shared-Wi-Fi PC Remote Strip: ONLY shown when iPhone & PC share Wi-Fi!
            if let peer = wifiSync.peer {
                VStack(alignment: .leading, spacing: 6) {
                    Text("SHARED WI-FI LINKED TO \(peer.hostname.uppercased()) · \(peer.model)")
                        .font(.system(size: 10, weight: .bold))
                        .foregroundStyle(Color.green)
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 6) {
                            pcQuickButton("PC Vol+", action: "volume_up")
                            pcQuickButton("PC Vol-", action: "volume_down")
                            pcQuickButton("PC Mute", action: "mute")
                            pcQuickButton("PC Desktop", action: "desktop")
                            pcQuickButton("PC Screen", action: "screenshot")
                            pcQuickButton("PC Health", action: "health")
                            pcQuickButton("PC Sit", action: "pose", value: "sit")
                            pcQuickButton("PC Walk", action: "pose", value: "walk")
                        }
                    }
                }
                .padding(9)
                .background(Color(hex: "#0B1629"))
                .clipShape(RoundedRectangle(cornerRadius: 12))
            }

            // Conversation Log
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 8) {
                        if brain.history.isEmpty {
                            chatBubble(
                                role: "assistant",
                                text: "Hi, I'm RAINA! I work 100% standalone offline on your iPhone—tap me to talk, learn concepts step by step, get coding help, calculate, set timers, or save memories. When we share Wi-Fi with your PC, I'll link up automatically!"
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

                TextField("Ask RAINA anything (100% offline ready)...", text: $draftText)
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
            }
        }
        .padding(12)
        .background(Color(hex: "#060D19").ignoresSafeArea())
        .sheet(isPresented: $showSettings) {
            settingsSheet
        }
        .onAppear {
            brain.onSpeechRecognized = { recognized in
                submitPrompt(recognized)
            }
            wifiSync.start(brain: brain)
        }
    }

    private var statusSubtitle: String {
        if let peer = wifiSync.peer {
            return "Shared Wi-Fi Synced (\(peer.hostname)) · \(brain.configuredStyle)"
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

    private func pcQuickButton(_ label: String, action: String, value: String = "") -> some View {
        Button {
            Task {
                if let detail = await wifiSync.sendQuickAction(action: action, value: value), !detail.isEmpty {
                    brain.appendTurn(role: "assistant", content: detail)
                    brain.speak(detail)
                }
            }
        } label: {
            Text(label)
                .font(.system(size: 11, weight: .bold))
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(Color(hex: "#10203A"))
                .foregroundStyle(Color.green)
                .clipShape(Capsule())
        }
    }

    private func submitPrompt(_ raw: String) {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        draftText = ""
        brain.appendTurn(role: "user", content: trimmed)

        Task {
            let activeStyle = brain.selectResponseStyle(for: trimmed)
            // Route to PC ONLY if currently sharing Wi-Fi with RAINA Desktop; otherwise 100% standalone offline!
            if let pcReply = await wifiSync.askDesktopPeer(text: trimmed, style: activeStyle) {
                await MainActor.run {
                    brain.appendTurn(role: "assistant", content: pcReply)
                    brain.speak(pcReply)
                }
                return
            }
            let localReply = await brain.answerStandalone(trimmed)
            await MainActor.run {
                brain.appendTurn(role: "assistant", content: localReply)
                brain.speak(localReply)
            }
        }
    }

    private var settingsSheet: some View {
        NavigationView {
            Form {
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

                Section("Shared-Wi-Fi Desktop Connection") {
                    Toggle("Auto-Connect ONLY on Shared Wi-Fi", isOn: $wifiSync.syncEnabled)
                    Text(wifiSync.peer != nil
                         ? "Connected on Shared Wi-Fi: \(wifiSync.peer!.hostname) (\(wifiSync.peer!.baseURL))"
                         : "Currently in 100% Standalone Offline iPhone Mode")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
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
                            }
                        }
                    }
                }

                Section("Saved Local iPhone Memories (\(brain.memories.count))") {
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
                        Button("Clear All Phone Memories", role: .destructive) {
                            brain.clearMemories()
                        }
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
        .preferredColorScheme(.dark)
    }
}
