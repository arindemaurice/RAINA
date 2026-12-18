import Combine
import Darwin
import Foundation
import Network

/// Zero-Config Shared-Wi-Fi Peer Discovery & Memory Sync for RAINA iOS.
/// Author: Arinde Maurice
///
/// Strict Rule:
/// - Runs 100% standalone offline on the iPhone by default.
/// - ONLY probes/connects to RAINA Desktop when `NWPathMonitor(requiredInterfaceType: .wifi)`
///   confirms active Wi-Fi connectivity AND a local RAINA peer (`RAINA_PEER_V1`) responds on the shared Wi-Fi subnet!
/// - Never uses cellular data or external cloud servers.
final class WifiPeerSync: ObservableObject {
    static let discoveryPort: UInt16 = 8767
    static let discoveryMagic = "RAINA_DISCOVER_V1"

    struct PeerStatus: Equatable {
        let baseURL: String
        let hostname: String
        let model: String
        let pose: String
    }

    /// Pure Standalone v1.1.0: Cross-device sync is deferred to a future release (disabled by default).
    @Published var syncEnabled: Bool = (UserDefaults.standard.object(forKey: "raina.wifiSyncEnabled") as? Bool) ?? false {
        didSet {
            UserDefaults.standard.set(syncEnabled, forKey: "raina.wifiSyncEnabled")
            if !syncEnabled { peer = nil }
        }
    }
    @Published var isOnWifi: Bool = false
    @Published var peer: PeerStatus? = nil

    private let wifiMonitor = NWPathMonitor(requiredInterfaceType: .wifi)
    private let monitorQueue = DispatchQueue(label: "com.arindemaurice.raina.wifimonitor")
    private var timer: Timer?
    private var cachedIP: String? = UserDefaults.standard.string(forKey: "raina.cachedPeerIP")
    private var cachedPort: Int = {
        let p = UserDefaults.standard.integer(forKey: "raina.cachedPeerPort")
        return p > 0 ? p : 8765
    }()
    private var syncedThisSession = false

    func start(brain: RainaStandaloneBrain) {
        wifiMonitor.pathUpdateHandler = { [weak self] path in
            let wifiSatisfied = (path.status == .satisfied)
            DispatchQueue.main.async {
                self?.isOnWifi = wifiSatisfied
                if !wifiSatisfied {
                    self?.peer = nil
                    self?.syncedThisSession = false
                }
            }
        }
        wifiMonitor.start(queue: monitorQueue)

        timer?.invalidate()
        timer = Timer.scheduledTimer(withTimeInterval: 5.0, repeats: true) { [weak self, weak brain] _ in
            guard let self = self, let brain = brain else { return }
            Task { await self.refreshSharedWifiPeer(brain: brain) }
        }
        Task { await refreshSharedWifiPeer(brain: brain) }
    }

    func stop() {
        timer?.invalidate()
        timer = nil
        wifiMonitor.cancel()
    }

    func refreshSharedWifiPeer(brain: RainaStandaloneBrain) async {
        guard syncEnabled && isOnWifi else {
            await MainActor.run { self.peer = nil }
            return
        }

        // 1. Check cached peer on shared Wi-Fi first
        if let ip = cachedIP, !ip.isEmpty {
            if let status = await probePeerStatus(baseURL: "http://\(ip):\(cachedPort)") {
                await handlePeerFound(status, brain: brain)
                return
            }
        }

        // 2. Broadcast UDP discovery packet (`RAINA_DISCOVER_V1`) on shared Wi-Fi port 8767
        if let discovered = await Task.detached(priority: .utility, operation: { Self.broadcastDiscoverUDP() }).value {
            if let status = await probePeerStatus(baseURL: "http://\(discovered.ip):\(discovered.port)") {
                cachedIP = discovered.ip
                cachedPort = discovered.port
                UserDefaults.standard.set(discovered.ip, forKey: "raina.cachedPeerIP")
                UserDefaults.standard.set(discovered.port, forKey: "raina.cachedPeerPort")
                await handlePeerFound(status, brain: brain)
                return
            }
        }

        await MainActor.run {
            self.peer = nil
            self.syncedThisSession = false
        }
    }

    private func handlePeerFound(_ status: PeerStatus, brain: RainaStandaloneBrain) async {
        await MainActor.run { self.peer = status }
        if !syncedThisSession {
            syncedThisSession = true
            await syncMemories(baseURL: status.baseURL, brain: brain)
        }
    }

    private func probePeerStatus(baseURL: String) async -> PeerStatus? {
        guard let url = URL(string: "\(baseURL)/api/status") else { return nil }
        var req = URLRequest(url: url)
        req.timeoutInterval = 1.2
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard (resp as? HTTPURLResponse)?.statusCode == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  (json["ok"] as? Bool) == true else { return nil }
            return PeerStatus(
                baseURL: baseURL,
                hostname: (json["hostname"] as? String) ?? "Desktop PC",
                model: (json["model"] as? String) ?? "Local Llama",
                pose: (json["pose"] as? String) ?? "ready"
            )
        } catch {
            return nil
        }
    }

    private func syncMemories(baseURL: String, brain: RainaStandaloneBrain) async {
        guard let url = URL(string: "\(baseURL)/api/sync") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 2.0
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let localTexts = await MainActor.run { brain.memories.prefix(30).map(\.content) }
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["memories": localTexts])
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard (resp as? HTTPURLResponse)?.statusCode == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let pcMems = json["memories"] as? [String] else { return }
            await MainActor.run { brain.mergeSyncedMemories(pcMems) }
        } catch {}
    }

    func askDesktopPeer(text: String, style: String) async -> String? {
        guard syncEnabled, isOnWifi, let activePeer = peer,
              let url = URL(string: "\(activePeer.baseURL)/api/chat") else { return nil }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 18.0
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["text": text, "style": style])
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard (resp as? HTTPURLResponse)?.statusCode == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let reply = json["reply"] as? String, !reply.isEmpty else { return nil }
            return reply
        } catch {
            await MainActor.run { self.peer = nil }
            return nil
        }
    }

    func sendQuickAction(action: String, value: String = "") async -> String? {
        guard syncEnabled, isOnWifi, let activePeer = peer,
              let url = URL(string: "\(activePeer.baseURL)/api/quick") else { return nil }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 3.0
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["action": action, "value": value])
        do {
            let (data, resp) = try await URLSession.shared.data(for: req)
            guard (resp as? HTTPURLResponse)?.statusCode == 200,
                  let json = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
            return json["detail"] as? String
        } catch {
            return nil
        }
    }

    /// Sends a single UDP subnet broadcast on port 8767 to discover RAINA Desktop on shared Wi-Fi.
    private static func broadcastDiscoverUDP() -> (ip: String, port: Int)? {
        let fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP)
        guard fd >= 0 else { return nil }
        defer { close(fd) }

        var yes: Int32 = 1
        setsockopt(fd, SOL_SOCKET, SO_BROADCAST, &yes, socklen_t(MemoryLayout<Int32>.size))
        var tv = timeval(tv_sec: 0, tv_usec: 600_000)
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, socklen_t(MemoryLayout<timeval>.size))

        var addr = sockaddr_in()
        addr.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_port = discoveryPort.bigEndian
        addr.sin_addr.s_addr = INADDR_BROADCAST

        let payload = Array(discoveryMagic.utf8)
        payload.withUnsafeBytes { ptr in
            withUnsafePointer(to: &addr) { saPtr in
                saPtr.withMemoryRebound(to: sockaddr.self, capacity: 1) { rawSa in
                    _ = sendto(fd, ptr.baseAddress, payload.count, 0, rawSa, socklen_t(MemoryLayout<sockaddr_in>.size))
                }
            }
        }

        var buf = [UInt8](repeating: 0, count: 512)
        var sender = sockaddr_in()
        var senderLen = socklen_t(MemoryLayout<sockaddr_in>.size)
        let n = withUnsafeMutablePointer(to: &sender) { saPtr in
            saPtr.withMemoryRebound(to: sockaddr.self, capacity: 1) { rawSa in
                recvfrom(fd, &buf, buf.count, 0, rawSa, &senderLen)
            }
        }
        guard n > 0 else { return nil }
        let data = Data(buf.prefix(n))
        guard let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              (json["magic"] as? String) == "RAINA_PEER_V1" else { return nil }

        var ipCString = [CChar](repeating: 0, count: Int(INET_ADDRSTRLEN))
        var sinAddr = sender.sin_addr
        inet_ntop(AF_INET, &sinAddr, &ipCString, socklen_t(INET_ADDRSTRLEN))
        let senderIP = String(cString: ipCString)
        let port = (json["port"] as? Int) ?? 8765
        return senderIP.isEmpty ? nil : (senderIP, port)
    }
}
