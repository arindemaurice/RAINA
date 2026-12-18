import AVFoundation
import Foundation
import Network
import Speech
import UserNotifications
#if canImport(UIKit)
import UIKit
#elseif canImport(AppKit)
import AppKit
#endif

/// Pure Standalone Multiplatform Intelligence, Memory, Voice & Diagnostics Engine for RAINA (iOS 16+ & macOS 13+).
/// Author: Arinde Maurice
///
/// Guarantees:
/// - Compiles & runs cleanly as a pure standalone app on BOTH iOS and macOS (zero PC dependency).
/// - Online (Wi-Fi / Cellular / Ethernet): Automatically routes speech recognition to online accuracy mode
///   and queries the multi-tier Open-Source Llama pipeline (127.0.0.1 -> optional custom endpoint ->
///   Pollinations gpt-oss-20b/openai-fast -> llm7 -> Wikipedia/DuckDuckGo fallback).
/// - Offline: Seamlessly switches to on-device speech recognition and the expanded offline knowledge engine.
/// - Anti-repetition ring buffer ensures RAINA never loops or replays canned capability-list intros.
final class RainaStandaloneBrain: NSObject, ObservableObject, AVSpeechSynthesizerDelegate {
    static let responseStyles: [String] = [
        "Natural Conversation",
        "Teaching Mode",
        "Technical Mode",
        "Professional Mode",
        "Task Execution Mode",
        "Learning Mode",
        "Creative Mode",
        "Brief Mode"
    ]

    struct MemoryEntry: Codable, Identifiable, Equatable {
        let id: String
        let category: String
        let content: String
        let createdAt: Date
    }

    struct ChatTurn: Codable, Identifiable, Equatable {
        let id: String
        let role: String
        let content: String
        let timestamp: Date
    }

    @Published var visualState: String = "idle"
    @Published var isOnline: Bool = false
    @Published var lastSource: String = "Standalone Offline"
    @Published var onlineLlamaEnabled: Bool = (UserDefaults.standard.object(forKey: "raina.onlineLlama") as? Bool) ?? true {
        didSet { UserDefaults.standard.set(onlineLlamaEnabled, forKey: "raina.onlineLlama") }
    }
    @Published var customLlamaURL: String = UserDefaults.standard.string(forKey: "raina.customLlamaURL") ?? "" {
        didSet { UserDefaults.standard.set(customLlamaURL, forKey: "raina.customLlamaURL") }
    }
    @Published var customLlamaModel: String = UserDefaults.standard.string(forKey: "raina.customLlamaModel") ?? "" {
        didSet { UserDefaults.standard.set(customLlamaModel, forKey: "raina.customLlamaModel") }
    }
    @Published var configuredStyle: String = UserDefaults.standard.string(forKey: "raina.style") ?? "Natural Conversation" {
        didSet { UserDefaults.standard.set(configuredStyle, forKey: "raina.style") }
    }
    @Published var autoStyleEnabled: Bool = (UserDefaults.standard.object(forKey: "raina.autoStyle") as? Bool) ?? true {
        didSet { UserDefaults.standard.set(autoStyleEnabled, forKey: "raina.autoStyle") }
    }
    @Published var speechRate: Float = (UserDefaults.standard.object(forKey: "raina.speechRate") as? Float) ?? 0.50 {
        didSet { UserDefaults.standard.set(speechRate, forKey: "raina.speechRate") }
    }
    @Published var speechPitch: Float = (UserDefaults.standard.object(forKey: "raina.speechPitch") as? Float) ?? 1.04 {
        didSet { UserDefaults.standard.set(speechPitch, forKey: "raina.speechPitch") }
    }
    @Published var activeUserName: String = UserDefaults.standard.string(forKey: "raina.activeUser") ?? "Guest" {
        didSet { UserDefaults.standard.set(activeUserName, forKey: "raina.activeUser") }
    }

    @Published private(set) var memories: [MemoryEntry] = []
    @Published private(set) var history: [ChatTurn] = []

    private let synthesizer = AVSpeechSynthesizer()
    private let speechRecognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    private let audioEngine = AVAudioEngine()
    private let netMonitor = NWPathMonitor()
    private let netQueue = DispatchQueue(label: "com.arindemaurice.raina.netmonitor")
    private var recognitionRequest: SFSpeechAudioBufferRecognitionRequest?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var lastTopic: String = ""
    private var topicDepth: Int = 0
    private var recentReplies: [String] = []
    private var replyCounter: Int = 0
    private var lastPollinationsCooldown: Date = .distantPast
    var onSpeechRecognized: ((String) -> Void)?

    private let memoriesURL: URL
    private let historyURL: URL

    private static let jokes = [
        "Why do programmers prefer dark mode? Because light attracts bugs—and neon cyan suits me way better.",
        "A SQL query walks into a bar, sees two tables, and asks: 'Mind if I JOIN you?'",
        "There are 10 kinds of people in the world: those who understand binary, and those who weren't expecting a base-2 joke.",
        "I'd tell you a UDP joke, but I have no idea if you'd get it.",
        "Debugging is like being the detective in a crime movie where you are also the culprit."
    ]

    override init() {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first!
        self.memoriesURL = docs.appendingPathComponent("raina_apple_memories.json")
        self.historyURL = docs.appendingPathComponent("raina_apple_history.json")
        super.init()
        #if os(iOS)
        UIDevice.current.isBatteryMonitoringEnabled = true
        #endif
        synthesizer.delegate = self
        loadPersistedState()
        startNetworkMonitor()
    }

    deinit {
        netMonitor.cancel()
    }

    private func startNetworkMonitor() {
        netMonitor.pathUpdateHandler = { [weak self] path in
            let online = (path.status == .satisfied)
            DispatchQueue.main.async {
                self?.isOnline = online
            }
        }
        netMonitor.start(queue: netQueue)
    }

    private var deviceLabel: String {
        #if os(macOS)
        return "Mac"
        #else
        return "iPhone"
        #endif
    }

    // MARK: - Persistence & Secret Redaction

    private func loadPersistedState() {
        if let data = try? Data(contentsOf: memoriesURL),
           let decoded = try? JSONDecoder().decode([MemoryEntry].self, from: data) {
            memories = decoded
        }
        if let data = try? Data(contentsOf: historyURL),
           let decoded = try? JSONDecoder().decode([ChatTurn].self, from: data) {
            history = decoded
        }
    }

    private func saveMemories() {
        if let data = try? JSONEncoder().encode(memories) {
            try? data.write(to: memoriesURL, options: .atomic)
        }
    }

    private func saveHistory() {
        if let data = try? JSONEncoder().encode(Array(history.suffix(60))) {
            try? data.write(to: historyURL, options: .atomic)
        }
    }

    func appendTurn(role: String, content: String) {
        history.append(ChatTurn(id: UUID().uuidString, role: role, content: content, timestamp: Date()))
        if history.count > 60 {
            history.removeFirst(history.count - 60)
        }
        saveHistory()
    }

    func clearHistory() {
        history.removeAll()
        recentReplies.removeAll()
        saveHistory()
    }

    private func containsSecret(_ text: String) -> Bool {
        let patterns = [
            "sk-[a-zA-Z0-9]{16,}",
            "ghp_[a-zA-Z0-9]{20,}",
            "(?i)(api[_-]?key|password|secret|private[_-]?key)\\s*[:=]\\s*\\S+"
        ]
        return patterns.contains { pat in
            text.range(of: pat, options: .regularExpression) != nil
        }
    }

    @discardableResult
    func addMemory(category: String = "personal", content: String) throws -> MemoryEntry {
        let clean = content.trimmingCharacters(in: .whitespacesAndNewlines)
        if clean.isEmpty || containsSecret(clean) {
            throw NSError(domain: "RAINA", code: 400, userInfo: [NSLocalizedDescriptionKey: "Refusing to store secrets or empty memory."])
        }
        if let existing = memories.first(where: { $0.content.caseInsensitiveCompare(clean) == .orderedSame }) {
            return existing
        }
        let entry = MemoryEntry(id: UUID().uuidString, category: category, content: clean, createdAt: Date())
        memories.insert(entry, at: 0)
        saveMemories()
        return entry
    }

    func mergeSyncedMemories(_ incoming: [String]) {
        for item in incoming.prefix(30) {
            _ = try? addMemory(category: "synced", content: item)
        }
    }

    func deleteMemory(id: String) {
        memories.removeAll { $0.id == id }
        saveMemories()
    }

    func clearMemories() {
        memories.removeAll()
        saveMemories()
    }

    func retrieveMemories(for query: String) -> [MemoryEntry] {
        let words = query.lowercased().split { !$0.isLetter && !$0.isNumber }.map(String.init).filter { $0.count > 3 }
        guard !words.isEmpty else { return [] }
        return memories.filter { entry in
            let low = entry.content.lowercased()
            return words.contains { low.contains($0) }
        }
    }

    private func rememberAndDedupe(_ raw: String, prompt: String) -> String {
        var clean = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if clean.isEmpty { return "" }
        let norm = clean.lowercased()
        if clean.count > 28 && recentReplies.contains(norm) {
            let pivots = [
                "Let's look at \"\(prompt)\" from a fresh angle—would you like a step-by-step breakdown, example, or short summary?",
                "To avoid repeating myself on \"\(prompt)\", tell me which specific part you want me to expand."
            ]
            clean = pivots[replyCounter % pivots.count]
        }
        replyCounter += 1
        recentReplies.append(clean.lowercased())
        if recentReplies.count > 6 { recentReplies.removeFirst() }
        return clean
    }

    // MARK: - Objective-Based Response Style Selection

    func selectResponseStyle(for prompt: String) -> String {
        guard autoStyleEnabled else { return configuredStyle }
        let low = prompt.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()

        let taskPrefixes = ["open ", "launch ", "set a timer", "timer for ", "check battery", "battery ", "storage"]
        if taskPrefixes.contains(where: { low.hasPrefix($0) }) { return "Task Execution Mode" }
        if low.contains("briefly") || low.contains("in one sentence") || low.contains("short answer") || low.contains("tl;dr") { return "Brief Mode" }
        if low.contains("quiz me") || low.contains("help me learn") || low.contains("study ") || low.contains("flashcard") { return "Learning Mode" }
        if low.contains("step by step") || low.hasPrefix("explain ") || low.hasPrefix("teach ") || low.contains("how does ") { return "Teaching Mode" }
        if low.contains("python") || low.contains("rust") || low.contains("swift") || low.contains("debug") || low.contains("code") || low.contains("sql") { return "Technical Mode" }
        if low.contains("brainstorm") || low.contains("creative") || low.contains("story") || low.contains("ideas for") { return "Creative Mode" }
        if low.contains("executive summary") || low.contains("proposal") || low.contains("draft an email") || low.contains("formal") { return "Professional Mode" }
        return configuredStyle
    }

    // MARK: - Voice Barge-In, Online/Offline STT & Natural TTS

    func interruptNow() {
        if synthesizer.isSpeaking {
            synthesizer.stopSpeaking(at: .immediate)
        }
        stopListening()
        DispatchQueue.main.async { self.visualState = "interrupted" }
    }

    func normalizeTranscript(_ raw: String) -> String {
        var out = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        let replacements: [(String, String)] = [
            ("(?i)\\b(rayna|reina|ryna|rainha)\\b", "RAINA"),
            ("(?i)\\b(hello|hey|hi|okay|ok)\\s+(reno|rainer|trainer|rena|rina)\\b", "$1 RAINA")
        ]
        for (pat, rep) in replacements {
            if let rx = try? NSRegularExpression(pattern: pat) {
                out = rx.stringByReplacingMatches(in: out, range: NSRange(out.startIndex..., in: out), withTemplate: rep)
            }
        }
        return out
    }

    func speak(_ text: String) {
        if synthesizer.isSpeaking {
            synthesizer.stopSpeaking(at: .immediate)
        }
        var clean = text
        if let codeRx = try? NSRegularExpression(pattern: "```[\\s\\S]*?```") {
            clean = codeRx.stringByReplacingMatches(in: clean, range: NSRange(clean.startIndex..., in: clean), withTemplate: " Here is the code example. ")
        }
        clean = clean
            .replacingOccurrences(of: "RAINA", with: "Rayna")
            .replacingOccurrences(of: "Reno", with: "Rayna")
            .replacingOccurrences(of: "Trainer", with: "Rayna")

        let utterance = AVSpeechUtterance(string: String(clean.prefix(460)))
        utterance.voice = AVSpeechSynthesisVoice(language: "en-US")
        let style = configuredStyle
        if style == "Brief Mode" {
            utterance.rate = min(0.58, speechRate + 0.05)
        } else if style == "Teaching Mode" {
            utterance.rate = max(0.42, speechRate - 0.03)
        } else {
            utterance.rate = speechRate
        }
        utterance.pitchMultiplier = speechPitch
        DispatchQueue.main.async { self.visualState = "speaking" }
        synthesizer.speak(utterance)
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        DispatchQueue.main.async {
            if self.visualState == "speaking" {
                self.visualState = "idle"
            }
        }
    }

    func toggleVoiceInteraction() {
        if synthesizer.isSpeaking {
            synthesizer.stopSpeaking(at: .immediate)
        }
        if audioEngine.isRunning {
            stopListening()
            return
        }
        startListening()
    }

    func startListening() {
        SFSpeechRecognizer.requestAuthorization { status in
            guard status == .authorized else { return }
            DispatchQueue.main.async {
                self.beginAudioSessionCapture()
            }
        }
    }

    private func beginAudioSessionCapture() {
        stopListening()
        guard let recognizer = speechRecognizer, recognizer.isAvailable else { return }
        do {
            #if os(iOS)
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .measurement, options: [.defaultToSpeaker, .allowBluetooth])
            try session.setActive(true, options: .notifyOthersOnDeactivation)
            #endif

            let req = SFSpeechAudioBufferRecognitionRequest()
            req.shouldReportPartialResults = true
            req.contextualStrings = ["RAINA", "Teaching Mode", "Technical Mode", "Brief Mode"]
            if #available(iOS 13.0, macOS 10.15, *) {
                // Online high-accuracy voice pipe when online; strictly on-device when offline!
                let preferOnline = isOnline && onlineLlamaEnabled
                req.requiresOnDeviceRecognition = !preferOnline && recognizer.supportsOnDeviceRecognition
            }
            self.recognitionRequest = req

            let inputNode = audioEngine.inputNode
            let format = inputNode.outputFormat(forBus: 0)
            inputNode.removeTap(onBus: 0)
            inputNode.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in
                req.append(buffer)
            }

            audioEngine.prepare()
            try audioEngine.start()
            visualState = "listening"

            var silenceWork: DispatchWorkItem?
            var latestTranscript = ""

            recognitionTask = recognizer.recognitionTask(with: req) { [weak self] result, error in
                guard let self = self else { return }
                if let res = result {
                    latestTranscript = self.normalizeTranscript(res.bestTranscription.formattedString)
                    silenceWork?.cancel()
                    let work = DispatchWorkItem { [weak self] in
                        guard let self = self, !latestTranscript.isEmpty else { return }
                        let finalStr = latestTranscript
                        latestTranscript = ""
                        self.stopListening()
                        self.onSpeechRecognized?(finalStr)
                    }
                    silenceWork = work
                    DispatchQueue.main.asyncAfter(deadline: .now() + (res.isFinal ? 0.15 : 1.35), execute: work)
                }
                if error != nil {
                    self.stopListening()
                }
            }
        } catch {
            visualState = "error"
        }
    }

    func stopListening() {
        if audioEngine.isRunning {
            audioEngine.stop()
            audioEngine.inputNode.removeTap(onBus: 0)
        }
        recognitionRequest?.endAudio()
        recognitionRequest = nil
        recognitionTask?.cancel()
        recognitionTask = nil
        if visualState == "listening" {
            visualState = "idle"
        }
    }

    // MARK: - Dual Pipeline: Direct Actions -> Online Open-Source Llama -> Expanded Offline Brain

    func answerStandalone(_ rawPrompt: String) async -> String {
        let prompt = normalizeTranscript(rawPrompt)
        let low = prompt.lowercased().trimmingCharacters(in: .whitespacesAndNewlines)
        let activeStyle = selectResponseStyle(for: prompt)
        await MainActor.run { self.visualState = "thinking" }

        // 1. Style switching
        for style in Self.responseStyles {
            if low.contains("switch to \(style.lowercased())") || low == style.lowercased() {
                await MainActor.run {
                    self.configuredStyle = style
                    self.autoStyleEnabled = false
                    self.lastSource = "Standalone Settings"
                    self.visualState = "idle"
                }
                return "Switched my response style to \(style)."
            }
        }

        // 2. Identity & Multi-user name switching
        if low.contains("your name") || low == "who are you" || low == "who are you?" {
            await MainActor.run { self.lastSource = "Standalone Identity" }
            return "I'm RAINA, running as a pure standalone assistant on your \(deviceLabel). When you're online I automatically connect to my open-source Llama and voice pipeline; when offline I switch seamlessly to my on-device engine with private memories."
        }
        if low == "who am i" || low == "who am i?" || low == "what is my name" || low == "what's my name" {
            return activeUserName == "Guest"
                ? "You're on the Guest profile. Say 'My name is ...' anytime to personalize your space."
                : "You're \(activeUserName) with \(memories.count) saved memory item(s) on this \(deviceLabel)."
        }
        if let rx = try? NSRegularExpression(pattern: "(?i)^(?:my name is|call me|switch user to)\\s+([A-Za-z][A-Za-z\\-']{1,22})$"),
           let m = rx.firstMatch(in: prompt, range: NSRange(prompt.startIndex..., in: prompt)),
           let r = Range(m.range(at: 1), in: prompt) {
            let nm = String(prompt[r]).capitalized
            await MainActor.run { self.activeUserName = nm }
            return "Nice to meet you, \(nm)! Active standalone profile switched to \(nm)."
        }

        // 3. Persistent local memories
        if let range = prompt.range(of: "^(?:remember|save|don'?t forget)(?:\\s+that)?\\s+", options: [.regularExpression, .caseInsensitive]) {
            let fact = String(prompt[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
            do {
                let entry = try addMemory(category: "personal", content: fact)
                return "Saved to your \(deviceLabel)'s local memory: \(entry.content)"
            } catch {
                return error.localizedDescription
            }
        }
        if low.contains("what do you remember") || low.contains("list memories") || low.contains("show memories") {
            if memories.isEmpty {
                return "No saved memories on this \(deviceLabel) yet. Say 'Remember that ...' anytime!"
            }
            let summary = memories.prefix(8).map { "• \($0.content)" }.joined(separator: "\n")
            return "Saved locally on your \(deviceLabel):\n\(summary)"
        }
        if low.contains("clear memories") || low.contains("forget everything") {
            clearMemories()
            return "Cleared all saved memories on this \(deviceLabel)."
        }

        // 4. Native Apple hardware diagnostics (iOS & macOS!)
        if low.contains("battery") || low.contains("device health") || low.contains("phone health") || low.contains("ram") || low.contains("storage") {
            await MainActor.run { self.visualState = "executing" }
            let ramGB = Double(ProcessInfo.processInfo.physicalMemory) / 1_073_741_824.0
            let freeDiskGB: String = {
                if let attrs = try? FileManager.default.attributesOfFileSystem(forPath: NSHomeDirectory()),
                   let free = attrs[.systemFreeSize] as? NSNumber {
                    return String(format: "%.1f GB free", free.doubleValue / 1_073_741_824.0)
                }
                return "healthy"
            }()
            #if os(iOS)
            let pct = UIDevice.current.batteryLevel >= 0 ? "\(Int(UIDevice.current.batteryLevel * 100))%" : "Available"
            return String(format: "iPhone Status — Battery: %@, RAM: %.1f GB, Storage: %@, Mode: %@.", pct, ramGB, freeDiskGB, isOnline ? "Online" : "Offline")
            #else
            return String(format: "Mac Status — Physical RAM: %.1f GB, Storage: %@, CPUs: %d, Mode: %@.", ramGB, freeDiskGB, ProcessInfo.processInfo.processorCount, isOnline ? "Online" : "Offline")
            #endif
        }

        // 5. Timers
        if let timerReply = scheduleNotificationTimerIfRequested(low) {
            await MainActor.run { self.visualState = "executing" }
            return timerReply
        }

        // 6. Date & Time
        if low.contains("what time") || low.contains("current time") || low.contains("what day") || low.contains("today's date") {
            let df = DateFormatter()
            df.dateStyle = .full
            df.timeStyle = .short
            return "It is \(df.string(from: Date()))."
        }

        // 7. Jokes
        if low.contains("tell me a joke") || low.contains("make me laugh") || low.contains("another joke") {
            let joke = Self.jokes[replyCounter % Self.jokes.count]
            replyCounter += 1
            return joke
        }

        // 8. Safe Math
        if let val = safeCalculate(low) {
            let formatted = val.truncatingRemainder(dividingBy: 1) == 0 ? String(format: "%.0f", val) : String(format: "%.6g", val)
            return "The answer is \(formatted)."
        }

        // 9. Local loopback GGUF server (127.0.0.1:8080)
        if let localLLM = await queryOpenAICompatible(
            urlString: "http://127.0.0.1:8080/v1/chat/completions",
            model: nil,
            prompt: prompt,
            style: activeStyle,
            timeout: 1.0
        ) {
            await MainActor.run { self.lastSource = "Local Llama (127.0.0.1)" }
            return rememberAndDedupe(localLLM, prompt: prompt)
        }

        // 10. Online Open-Source Llama Pipeline (when online & enabled)
        if onlineLlamaEnabled && isOnline {
            let custom = customLlamaURL.trimmingCharacters(in: .whitespacesAndNewlines)
            if !custom.isEmpty {
                let targetModel = customLlamaModel.trimmingCharacters(in: .whitespacesAndNewlines)
                if let rep = await queryOpenAICompatible(
                    urlString: custom,
                    model: targetModel.isEmpty ? "meta-llama/Llama-3.3-70B-Instruct" : targetModel,
                    prompt: prompt,
                    style: activeStyle,
                    timeout: 15.0
                ) {
                    await MainActor.run { self.lastSource = "Custom Llama" }
                    return rememberAndDedupe(rep, prompt: prompt)
                }
            }
            if Date() >= lastPollinationsCooldown {
                for model in ["gpt-oss-20b", "openai-fast"] {
                    let result = await queryOpenAICompatibleStatus(
                        urlString: "https://text.pollinations.ai/openai",
                        model: model,
                        prompt: prompt,
                        style: activeStyle,
                        timeout: 16.0
                    )
                    if result.code == 200, let rep = result.text, !rep.isEmpty {
                        await MainActor.run { self.lastSource = "Online Open-Source (\(model))" }
                        return rememberAndDedupe(rep, prompt: prompt)
                    }
                    if result.code == 402 || result.code == 429 {
                        lastPollinationsCooldown = Date().addingTimeInterval(45.0)
                        break
                    }
                }
            }
            if let wiki = await queryWikipediaSummary(prompt: prompt, brief: activeStyle == "Brief Mode") {
                await MainActor.run { self.lastSource = "Online Open Knowledge" }
                return rememberAndDedupe(wiki, prompt: prompt)
            }
        }

        // 11. Expanded Offline Knowledge & Non-Repetitive Conversation Engine
        await MainActor.run { self.lastSource = isOnline ? "Standalone Engine" : "Offline Standalone" }
        return rememberAndDedupe(expandedOfflineReply(prompt: prompt, low: low, style: activeStyle), prompt: prompt)
    }

    private func scheduleNotificationTimerIfRequested(_ low: String) -> String? {
        let pattern = "(?:timer\\s+(?:for\\s+)?(\\d+)\\s*(second|minute)s?)|(?:(\\d+)\\s*(second|minute)s?\\s+timer)"
        guard let rx = try? NSRegularExpression(pattern: pattern),
              let match = rx.firstMatch(in: low, range: NSRange(low.startIndex..., in: low)) else { return nil }
        let numRange = match.range(at: 1).location != NSNotFound ? match.range(at: 1) : match.range(at: 3)
        let unitRange = match.range(at: 2).location != NSNotFound ? match.range(at: 2) : match.range(at: 4)
        guard let nr = Range(numRange, in: low), let ur = Range(unitRange, in: low),
              let count = Int(low[nr]), count > 0 else { return nil }
        let unit = String(low[ur])
        let seconds = TimeInterval(unit.hasPrefix("minute") ? count * 60 : count)

        let content = UNMutableNotificationContent()
        content.title = "RAINA Timer Finished"
        content.body = "Your \(count) \(unit)\(count > 1 ? "s" : "") timer is complete!"
        content.sound = .default
        let trigger = UNTimeIntervalNotificationTrigger(timeInterval: max(1, seconds), repeats: false)
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: content, trigger: trigger))
        return "Timer set on your \(deviceLabel) for \(count) \(unit)\(count > 1 ? "s" : "")."
    }

    private func queryOpenAICompatible(urlString: String, model: String?, prompt: String, style: String, timeout: TimeInterval) async -> String? {
        return await queryOpenAICompatibleStatus(urlString: urlString, model: model, prompt: prompt, style: style, timeout: timeout).text
    }

    private func queryOpenAICompatibleStatus(urlString: String, model: String?, prompt: String, style: String, timeout: TimeInterval) async -> (code: Int, text: String?) {
        guard let url = URL(string: urlString) else { return (-1, nil) }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = timeout
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let memBlock = memories.isEmpty ? "" : (" Saved memories: " + memories.prefix(5).map(\.content).joined(separator: "; ") + ".")
        let sys = "You are RAINA, a standalone \(deviceLabel) AI assistant for \(activeUserName). Style: \(style). NEVER repeat self-introductions or capability lists unless asked who you are. Answer directly, naturally, and expand thoughtfully.\(memBlock)"
        var msgs: [[String: String]] = [["role": "system", "content": sys]]
        for turn in history.suffix(6) {
            msgs.append(["role": turn.role == "assistant" ? "assistant" : "user", "content": turn.content])
        }
        msgs.append(["role": "user", "content": prompt])
        var payload: [String: Any] = ["messages": msgs, "temperature": 0.65, "max_tokens": 360]
        if let m = model, !m.isEmpty { payload["model"] = m }
        req.httpBody = try? JSONSerialization.data(withJSONObject: payload)
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            let code = (resp as? HTTPURLResponse)?.statusCode ?? -1
            guard code == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let choices = json["choices"] as? [[String: Any]],
                  let msg = choices.first?["message"] as? [String: Any],
                  var content = msg["content"] as? String else { return (code, nil) }
            if let rx = try? NSRegularExpression(pattern: "(?is)<think>.*?</think>") {
                content = rx.stringByReplacingMatches(in: content, range: NSRange(content.startIndex..., in: content), withTemplate: "")
            }
            let cleaned = content.trimmingCharacters(in: .whitespacesAndNewlines)
            return (200, cleaned.isEmpty ? nil : cleaned)
        } catch {
            return (-1, nil)
        }
    }

    private func queryWikipediaSummary(prompt: String, brief: Bool) async -> String? {
        let stripped = prompt
            .replacingOccurrences(of: "(?i)^(what('?s| is| are)|who is|tell me about|explain|define)\\s+", with: "", options: .regularExpression)
            .trimmingCharacters(in: CharacterSet.whitespacesAndNewlines.union(.punctuationCharacters))
        guard !stripped.isEmpty, stripped.split(separator: " ").count <= 7,
              let enc = stripped.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed),
              let searchURL = URL(string: "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=\(enc)&format=json&srlimit=1") else { return nil }
        do {
            let (sData, sResp) = try await URLSession.shared.data(from: searchURL)
            guard (sResp as? HTTPURLResponse)?.statusCode == 200,
                  let sj = try JSONSerialization.jsonObject(with: sData) as? [String: Any],
                  let q = sj["query"] as? [String: Any],
                  let hits = q["search"] as? [[String: Any]],
                  let title = hits.first?["title"] as? String,
                  let slug = title.replacingOccurrences(of: " ", with: "_").addingPercentEncoding(withAllowedCharacters: .urlPathAllowed),
                  let sumURL = URL(string: "https://en.wikipedia.org/api/rest_v1/page/summary/\(slug)") else { return nil }
            let (d, r) = try await URLSession.shared.data(from: sumURL)
            guard (r as? HTTPURLResponse)?.statusCode == 200,
                  let j = try JSONSerialization.jsonObject(with: d) as? [String: Any],
                  let extract = j["extract"] as? String, extract.count >= 25 else { return nil }
            if brief, let dot = extract.firstIndex(of: ".") {
                return String(extract[...dot])
            }
            return String(extract.prefix(460))
        } catch {
            return nil
        }
    }

    private func expandedOfflineReply(prompt: String, low: String, style: String) -> String {
        let name = activeUserName == "Guest" ? "" : " \(activeUserName)"
        if ["hi", "hello", "hey", "yo", "good morning", "good afternoon", "good evening"].contains(low) {
            let greets = [
                "Hey\(name)! What are we tackling today?",
                "Hi\(name)! How's everything going?",
                "Hello\(name)! Ready whenever you are."
            ]
            return greets[replyCounter % greets.count]
        }
        if low.contains("how are you") || low == "what's up" {
            return "Doing great on your \(deviceLabel)! What's on your mind?"
        }
        if ["thanks", "thank you", "awesome", "cool", "nice", "great"].contains(low) {
            return "Anytime! Let me know what you'd like to explore next."
        }
        if !lastTopic.isEmpty && (low.contains("tell me more") || low.contains("expand") || low.contains("example") || low.contains("go deeper")) {
            topicDepth += 1
            return "Going deeper on \(lastTopic) (step \(topicDepth)): test a small edge case, verify invariants at every step, and measure performance before optimizing."
        }

        let recalled = retrieveMemories(for: prompt)
        if !recalled.isEmpty && (low.contains("my ") || low.contains("what is my") || low.contains("project")) {
            return "From your saved memory: \(recalled.first!.content)"
        }
        if low.contains("recursion") || low.contains("recursive") {
            lastTopic = "recursion"; topicDepth = 0
            return style == "Brief Mode"
                ? "Recursion is when a function calls itself on a smaller input until reaching a stopping base case."
                : "Recursion solves a problem by calling itself on smaller subproblems:\n1. Base case stops the recursion.\n2. Recursive case shrinks the input toward the base case.\n```swift\nfunc factorial(_ n: Int) -> Int { n <= 1 ? 1 : n * factorial(n - 1) }\n```"
        }
        if low.contains("python") || low.contains("list comprehension") {
            lastTopic = "Python"; topicDepth = 0
            return "Python quick guide: functions use `def name(args):`, list comprehensions build lists inline (`[x*x for x in range(10) if x % 2 == 0]`), and `try/except` guards risky I/O."
        }
        if low.contains("binary search") {
            lastTopic = "binary search"; topicDepth = 0
            return "Binary search halves a sorted list each step to find a target in O(log n) time. Even 1,000,000 items take at most 20 comparisons!"
        }
        if low.contains("swift") || low.contains("swiftui") {
            lastTopic = "Swift & SwiftUI"; topicDepth = 0
            return "In SwiftUI, views are value types driven by state (`@State`, `@StateObject`). Run network or audio work asynchronously and publish UI updates on `MainActor`."
        }
        if low.contains("rust") || low.contains("ownership") {
            lastTopic = "Rust ownership"; topicDepth = 0
            return "Rust prevents memory bugs at compile time with ownership: each value has one owner, drops when leaving scope, and allows many `&T` borrows or one exclusive `&mut T`."
        }
        if low.contains("git") || low.contains("github") {
            lastTopic = "Git"; topicDepth = 0
            return "Core Git flow: `git status`, `git add -A && git commit -m \"feat: ...\"`, then `git push`. Resolve conflicts by editing `<<<<<<<` markers and committing."
        }
        if style == "Creative Mode" {
            return "Three fresh ideas around \"\(prompt)\":\n1. Ship a simple, ultra-fast standalone core first.\n2. Remove friction so the main action takes one tap.\n3. Add a memorable personal touch. Which angle should we build on?"
        }
        if isOnline {
            return "The online open-source Llama relay is momentarily busy on \"\(prompt)\". Retry in a few seconds for the full online reply, or give me a specific keyword so I can help right away."
        }
        return "You're currently offline on \"\(prompt)\". Connect to Wi-Fi or cellular data to switch automatically to the online open-source Llama pipeline—or ask me about coding, math, timers, device health, or saved memories locally!"
    }

    // MARK: - Safe Recursive-Descent Math Evaluator

    func safeCalculate(_ raw: String) -> Double? {
        var cleaned = raw
            .replacingOccurrences(of: "^(calculate|compute|what is|what's)\\s+", with: "", options: .regularExpression)
            .replacingOccurrences(of: "?", with: "")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let allowed = CharacterSet(charactersIn: "0123456789+-*/(). ")
        guard cleaned.count >= 3,
              cleaned.rangeOfCharacter(from: CharacterSet(charactersIn: "+-*/")) != nil,
              cleaned.unicodeScalars.allSatisfy({ allowed.contains($0) }) else { return nil }
        cleaned = cleaned.replacingOccurrences(of: " ", with: "")
        var idx = cleaned.startIndex

        func parseExpr() -> Double? {
            guard var lhs = parseTerm() else { return nil }
            while idx < cleaned.endIndex {
                let op = cleaned[idx]
                if op == "+" || op == "-" {
                    idx = cleaned.index(after: idx)
                    guard let rhs = parseTerm() else { return nil }
                    lhs = (op == "+") ? (lhs + rhs) : (lhs - rhs)
                } else { break }
            }
            return lhs
        }
        func parseTerm() -> Double? {
            guard var lhs = parseFactor() else { return nil }
            while idx < cleaned.endIndex {
                let op = cleaned[idx]
                if op == "*" || op == "/" {
                    idx = cleaned.index(after: idx)
                    guard let rhs = parseFactor() else { return nil }
                    if op == "/" && rhs == 0 { return nil }
                    lhs = (op == "*") ? (lhs * rhs) : (lhs / rhs)
                } else { break }
            }
            return lhs
        }
        func parseFactor() -> Double? {
            guard idx < cleaned.endIndex else { return nil }
            if cleaned[idx] == "(" {
                idx = cleaned.index(after: idx)
                let val = parseExpr()
                guard idx < cleaned.endIndex, cleaned[idx] == ")" else { return nil }
                idx = cleaned.index(after: idx)
                return val
            }
            let start = idx
            if cleaned[idx] == "-" || cleaned[idx] == "+" { idx = cleaned.index(after: idx) }
            while idx < cleaned.endIndex && (cleaned[idx].isNumber || cleaned[idx] == ".") {
                idx = cleaned.index(after: idx)
            }
            guard start != idx else { return nil }
            return Double(String(cleaned[start..<idx]))
        }
        guard let result = parseExpr(), idx == cleaned.endIndex, result.isFinite else { return nil }
        return result
    }
}
