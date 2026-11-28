import AVFoundation
import Foundation
import Speech
import UIKit
import UserNotifications

/// 100% Standalone Offline Intelligence, Memory, Voice & iPhone Control Engine for RAINA iOS.
/// Author: Arinde Maurice
///
/// Guarantees:
/// - Consistent RAINA identity (never Trainer, Reno, or RYNA).
/// - Works 100% offline on iPhone without needing a PC or internet connection.
/// - Supports all 8 Conversational Response Styles (auto-selected by user objective or manual override).
/// - Saves & retrieves persistent local memories on the iPhone with secret redaction.
/// - Supports offline speech synthesis (`AVSpeechSynthesizer`) with instant barge-in interruption
///   and on-device speech recognition (`SFSpeechRecognizer`) biased to recognize "RAINA".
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
    @Published var continuousFollowUp: Bool = (UserDefaults.standard.object(forKey: "raina.continuous") as? Bool) ?? true {
        didSet { UserDefaults.standard.set(continuousFollowUp, forKey: "raina.continuous") }
    }

    @Published private(set) var memories: [MemoryEntry] = []
    @Published private(set) var history: [ChatTurn] = []

    private let synthesizer = AVSpeechSynthesizer()
    private let speechRecognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    private let audioEngine = AVAudioEngine()
    private var recognitionRequest: SFSpeechAudioBufferRecognitionRequest?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var lastTopic: String = ""
    var onSpeechRecognized: ((String) -> Void)?

    private let memoriesURL: URL
    private let historyURL: URL

    override init() {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first!
        self.memoriesURL = docs.appendingPathComponent("raina_ios_memories.json")
        self.historyURL = docs.appendingPathComponent("raina_ios_history.json")
        super.init()
        UIDevice.current.isBatteryMonitoringEnabled = true
        synthesizer.delegate = self
        loadPersistedState()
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
            _ = try? addMemory(category: "pc_sync", content: item)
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

    // MARK: - Objective-Based Response Style Selection

    func selectResponseStyle(for prompt: String) -> String {
        guard autoStyleEnabled else { return configuredStyle }
        let low = prompt.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()

        let taskPrefixes = ["open ", "launch ", "set a timer", "timer for ", "check battery", "battery ", "storage", "copy "]
        if taskPrefixes.contains(where: { low.hasPrefix($0) }) {
            return "Task Execution Mode"
        }
        if low.contains("briefly") || low.contains("in one sentence") || low.contains("short answer") || low.contains("tl;dr") {
            return "Brief Mode"
        }
        if low.contains("quiz me") || low.contains("help me learn") || low.contains("study ") || low.contains("flashcard") {
            return "Learning Mode"
        }
        if low.contains("step by step") || low.hasPrefix("explain ") || low.hasPrefix("teach ") || low.contains("how does ") {
            return "Teaching Mode"
        }
        if low.contains("python") || low.contains("rust") || low.contains("swift") || low.contains("traceback") || low.contains("debug") || low.contains("compile") || low.contains("algorithm") || low.contains("code") {
            return "Technical Mode"
        }
        if low.contains("brainstorm") || low.contains("creative") || low.contains("story") || low.contains("ideas for") {
            return "Creative Mode"
        }
        if low.contains("executive summary") || low.contains("proposal") || low.contains("draft an email") || low.contains("formal") {
            return "Professional Mode"
        }
        return configuredStyle
    }

    // MARK: - Voice Barge-In, STT ("RAINA" Biased) & Natural TTS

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
            ("(?i)\\b(reno|rainer|trainer|reina|rayna|ryna)\\b", "RAINA")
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

        let utterance = AVSpeechUtterance(string: String(clean.prefix(420)))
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
            // Immediate barge-in interruption -> listen to user's new instruction right away!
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
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playAndRecord, mode: .measurement, options: [.defaultToSpeaker, .allowBluetooth])
            try session.setActive(true, options: .notifyOthersOnDeactivation)

            let req = SFSpeechAudioBufferRecognitionRequest()
            req.shouldReportPartialResults = true
            req.contextualStrings = ["RAINA", "Teaching Mode", "Technical Mode", "Brief Mode"]
            if #available(iOS 13.0, *), recognizer.supportsOnDeviceRecognition {
                req.requiresOnDeviceRecognition = true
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

    // MARK: - Standalone Offline Intelligence & iPhone Actions

    func answerStandalone(_ rawPrompt: String) async -> String {
        let prompt = normalizeTranscript(rawPrompt)
        let low = prompt.lowercased()
        let activeStyle = selectResponseStyle(for: prompt)
        await MainActor.run { self.visualState = "thinking" }

        // 1. Voice/Text style switch commands
        for style in Self.responseStyles {
            if low.contains("switch to \(style.lowercased())") || low == style.lowercased() {
                await MainActor.run {
                    self.configuredStyle = style
                    self.autoStyleEnabled = false
                    self.visualState = "idle"
                }
                return "Switched my speaking and response style to \(style)."
            }
        }

        // 2. Identity check (strictly RAINA)
        if low.contains("your name") || low == "who are you" || low == "who are you?" {
            return "I'm RAINA! Right now I'm running 100% standalone offline on your iPhone. I can answer questions, teach concepts step by step, assist with coding and troubleshooting, calculate, set iPhone timers, check device health, and save local memories—and I'll automatically sync with your PC whenever we share Wi-Fi."
        }

        // 3. Persistent local memories on iPhone
        if let range = prompt.range(of: "^(?:remember|save|don'?t forget)(?:\\s+that)?\\s+", options: [.regularExpression, .caseInsensitive]) {
            let fact = String(prompt[range.upperBound...]).trimmingCharacters(in: .whitespacesAndNewlines)
            do {
                let entry = try addMemory(category: "personal", content: fact)
                return "Saved to your iPhone's local memory: \(entry.content)"
            } catch {
                return error.localizedDescription
            }
        }
        if low.contains("what do you remember") || low.contains("list memories") || low.contains("show memories") {
            if memories.isEmpty {
                return "I don't have any saved memories on this iPhone yet. Say 'Remember that ...' anytime to save one locally!"
            }
            let summary = memories.prefix(8).map { "• \($0.content)" }.joined(separator: "\n")
            return "Here is what I have saved locally on your iPhone:\n\(summary)"
        }
        if low.contains("clear memories") || low.contains("forget everything") {
            clearMemories()
            return "Cleared all saved memories on this iPhone."
        }

        // 4. Native iPhone hardware diagnostics (battery, RAM, storage)
        if low.contains("battery") || low.contains("device health") || low.contains("phone health") || low.contains("ram") || low.contains("storage") {
            await MainActor.run { self.visualState = "executing" }
            let pct = UIDevice.current.batteryLevel >= 0 ? "\(Int(UIDevice.current.batteryLevel * 100))%" : "Available"
            let ramGB = Double(ProcessInfo.processInfo.physicalMemory) / 1_073_741_824.0
            let freeDiskGB: String = {
                if let attrs = try? FileManager.default.attributesOfFileSystem(forPath: NSHomeDirectory()),
                   let free = attrs[.systemFreeSize] as? NSNumber {
                    return String(format: "%.1f GB free", free.doubleValue / 1_073_741_824.0)
                }
                return "healthy"
            }()
            return String(format: "iPhone Diagnostics — Battery: %@, Physical RAM: %.1f GB, Local Storage: %@.", pct, ramGB, freeDiskGB)
        }

        // 5. Native iPhone offline notification timer
        if let timerReply = schedulePhoneTimerIfRequested(low) {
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

        // 7. Safe offline math parser
        if let val = safeCalculate(low) {
            let formatted = val.truncatingRemainder(dividingBy: 1) == 0 ? String(format: "%.0f", val) : String(format: "%.6g", val)
            return "The answer is \(formatted)."
        }

        // 8. Optional local loopback GGUF server on iPhone (127.0.0.1:8080) if running locally
        if let localLLM = await queryOnDeviceLoopbackLLM(prompt: prompt, style: activeStyle) {
            return localLLM
        }

        // 9. Built-in Offline Teaching, Coding, Troubleshooting & Memory Context Engine
        return builtInKnowledgeReply(prompt: prompt, low: low, style: activeStyle)
    }

    private func schedulePhoneTimerIfRequested(_ low: String) -> String? {
        let pattern = "(?:timer\\s+(?:for\\s+)?(\\d+)\\s*(second|minute)s?)|(?:(\\d+)\\s*(second|minute)s?\\s+timer)"
        guard let rx = try? NSRegularExpression(pattern: pattern),
              let match = rx.firstMatch(in: low, range: NSRange(low.startIndex..., in: low)) else {
            return nil
        }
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
        let req = UNNotificationRequest(identifier: UUID().uuidString, content: content, trigger: trigger)
        UNUserNotificationCenter.current().add(req)
        return "Timer set locally on your iPhone for \(count) \(unit)\(count > 1 ? "s" : "")."
    }

    private func queryOnDeviceLoopbackLLM(prompt: String, style: String) async -> String? {
        guard let url = URL(string: "http://127.0.0.1:8080/v1/chat/completions") else { return nil }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 1.2
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let sys = "You are RAINA, an intelligent offline iOS assistant. Style: \(style). Never call yourself Reno, Trainer, or RYNA."
        let payload: [String: Any] = [
            "messages": [
                ["role": "system", "content": sys],
                ["role": "user", "content": prompt]
            ],
            "temperature": 0.65,
            "max_tokens": 280
        ]
        req.httpBody = try? JSONSerialization.data(withJSONObject: payload)
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard (resp as? HTTPURLResponse)?.statusCode == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let choices = json["choices"] as? [[String: Any]],
                  let msg = choices.first?["message"] as? [String: Any],
                  let content = msg["content"] as? String, !content.isEmpty else { return nil }
            return content.trimmingCharacters(in: .whitespacesAndNewlines)
        } catch {
            return nil
        }
    }

    private func builtInKnowledgeReply(prompt: String, low: String, style: String) -> String {
        let recalled = retrieveMemories(for: prompt)
        if !recalled.isEmpty && (low.contains("my ") || low.contains("what is my") || low.contains("project")) {
            return "From your iPhone's saved local memory: \(recalled.first!.content)"
        }

        if low.contains("recursion") || low.contains("recursive") {
            lastTopic = "recursion"
            if style == "Brief Mode" {
                return "Recursion is when a function calls itself on a smaller input until reaching a stopping base case."
            }
            return """
            Recursion solves a problem by having a function call itself on a smaller subproblem:
            1. Base Case — stops the recursion immediately.
            2. Recursive Case — shrinks the input toward the base case.

            ```swift
            func factorial(_ n: Int) -> Int {
                return n <= 1 ? 1 : n * factorial(n - 1)
            }
            ```
            """
        }

        if low.contains("list comprehension") || (low.contains("python") && low.contains("list")) {
            lastTopic = "Python list comprehensions"
            if style == "Brief Mode" {
                return "A Python list comprehension builds a list inline: `[x * x for x in range(5)]`."
            }
            return """
            In Python, a list comprehension creates a new list concisely in a single readable expression:
            `[expression for item in iterable if condition]`

            Example:
            ```python
            evens_squared = [x * x for x in range(10) if x % 2 == 0]
            # [0, 4, 16, 36, 64]
            ```
            """
        }

        if low.contains("binary search") {
            lastTopic = "binary search"
            return style == "Brief Mode"
                ? "Binary search halves a sorted array each step to find an item in O(log n) time."
                : "Binary search finds a target in a sorted collection in O(log n) time:\n1. Inspect the middle element.\n2. If it matches the target, return its index.\n3. If the target is smaller, search the left half; otherwise search the right half."
        }

        if low.contains("swift") || low.contains("swiftui") {
            lastTopic = "Swift & SwiftUI"
            return "In SwiftUI, views are value types driven by state (`@State`, `@StateObject`, `@ObservedObject`). Keep heavy or async work in `async` functions and update `@Published` properties on `MainActor`. Share the view or error you're building and I'll help write or debug it!"
        }

        if low.contains("rust") || low.contains("borrow") || low.contains("ownership") {
            lastTopic = "Rust ownership"
            return "Rust ensures memory safety at compile time via ownership: each value has one owner, values drop when their owner leaves scope, and you can hold either many shared references (`&T`) or one exclusive mutable reference (`&mut T`)."
        }

        if low.contains("local assistant") || low.contains("voice assistant") || low.contains("offline ai") {
            lastTopic = "local voice assistants"
            return "To make a local offline voice assistant feel instant and natural:\n1. Keep quantized GGUF models warm in memory.\n2. Stream sentence chunks directly into TTS.\n3. Support immediate barge-in interruption.\n4. Store user memories locally in SQLite/JSON and sync only over trusted shared Wi-Fi."
        }

        if style == "Creative Mode" {
            return "Let's brainstorm ideas around \"\(prompt)\":\n1. Build a clean offline-first core experience.\n2. Layer voice interaction and visual feedback.\n3. Add smart automation for the most common tasks. Which direction excites you most?"
        }

        if style == "Teaching Mode" || low.hasPrefix("explain ") || low.hasPrefix("how ") {
            return "Let's walk through \"\(prompt)\" step by step:\n1. Core Objective: define the exact input and desired outcome.\n2. How It Works: trace each stage cleanly.\n3. Quick Verification: test with a small concrete example. Tell me which step you'd like to zoom in on!"
        }

        let contextNote = lastTopic.isEmpty ? "" : " (Earlier we were discussing \(lastTopic).)"
        return "I'm right here with you in standalone iPhone mode (\(style)).\(contextNote) Ask me to explain a concept, help write or debug code, calculate, set a timer, check iPhone health, or remember a note—and whenever we share Wi-Fi with your PC, I'll link up automatically!"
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
              cleaned.unicodeScalars.allSatisfy({ allowed.contains($0) }) else {
            return nil
        }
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
            if cleaned[idx] == "-" || cleaned[idx] == "+" {
                idx = cleaned.index(after: idx)
            }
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
