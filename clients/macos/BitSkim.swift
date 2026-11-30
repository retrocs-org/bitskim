import Security

private enum PairingKeyStore {
    private static func query(_ account: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "org.bitskim.pairing-key.v1", kSecAttrAccount as String: account]
    }
    static func load(_ account: String) throws -> String? {
        var request = query(account); request[kSecReturnData as String] = true; request[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?; let status = SecItemCopyMatching(request as CFDictionary, &result)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = result as? Data, let key = String(data: data, encoding: .utf8) else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(status)) }
        return key
    }
    static func save(_ key: String, account: String) throws {
        let request = query(account)
        if key.isEmpty {
            let status = SecItemDelete(request as CFDictionary)
            guard status == errSecSuccess || status == errSecItemNotFound else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(status)) }; return
        }
        let value = [kSecValueData as String: Data(key.utf8)]
        var status = SecItemUpdate(request as CFDictionary, value as CFDictionary)
        if status == errSecItemNotFound {
            var item = request; item.merge(value) { _, new in new }; item[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
            status = SecItemAdd(item as CFDictionary, nil)
        }
        guard status == errSecSuccess, try load(account) == key else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(status)) }
    }
}
import SwiftUI
import AppKit
import UniformTypeIdentifiers
import CoreImage.CIFilterBuiltins
import Darwin

private func text<T>(_ value: T) -> String {
    var copy = value
    return withUnsafePointer(to: &copy) {
        $0.withMemoryRebound(to: CChar.self, capacity: MemoryLayout<T>.size) { String(cString: $0) }
    }
}
struct Peer: Identifiable, Equatable {
    let id: String, name: String, platform: String, address: String
    let port: UInt16
    var favoriteIndex: Int? = nil
    var features: UInt32 = 0
    var receiverLimits = "Capabilities checked when connecting"
    var symbolName: String {
        let kind = platform.lowercased(), label = name.lowercased()
        if kind.contains("ipad") || (kind.contains("ios") && label.contains("ipad")) { return "ipad" }
        if kind.contains("ios") || kind.contains("iphone") { return "iphone" }
        return kind.contains("amiga") ? "desktopcomputer" : "laptopcomputer"
    }
    var endpointLabel: String { address + ":" + String(port) }
    var transferFeatures: String {
        var options = ["File transfers"]
        if features & UInt32(BS_CAP_DIRECTORIES) != 0 { options.append("Folder transfers available") }
        if features & UInt32(BS_CAP_BATCH) != 0 { options.append("Batch approval available") }
        if features & UInt32(BS_CAP_TLS) != 0 { options.append("TLS available") }
        if features & UInt32(BS_CAP_DEVICE_TRUST) != 0 { options.append("Verified device pairing available") }
        if features & UInt32(BS_CAP_DISK_VERIFY) != 0 { options.append("Written-file verification available") }
        if features & UInt32(BS_CAP_RESUME) != 0 { options.append("Interrupted-file resume available") }
        return options.joined(separator: " · ") + "\n" + receiverLimits + "\nActive-file pause is not supported. Queue pause takes effect after the current file."
    }
}

struct PeerComputer: Identifiable {
    let id: String, name: String, platform: String
    let endpoints: [Peer]
    static func grouped(_ peers: [Peer]) -> [PeerComputer] {
        var order: [String] = [], groups: [String: [Peer]] = [:], seen: Set<String> = []
        for peer in peers where seen.insert(peer.id).inserted {
            let identity = peer.id.count > 32 ? String(peer.id.prefix(32)) : peer.id
            if groups[identity] == nil { order.append(identity) }
            groups[identity, default: []].append(peer)
        }
        return order.compactMap { id in
            guard let endpoints = groups[id], let first = endpoints.first else { return nil }
            return PeerComputer(id: id, name: first.name, platform: first.platform, endpoints: endpoints.sorted { $0.endpointLabel < $1.endpointLabel })
        }
    }
}

final class CollectionTable: NSObject, NSTableViewDataSource {
    let engine: OpaquePointer
    let first: Int
    let count: Int
    let serial: UInt
    init(engine: OpaquePointer, first: Int, count: Int) {
        self.engine = engine; self.first = first; self.count = count
        self.serial = bs_transfer_serial(engine)
    }
    func numberOfRows(in tableView: NSTableView) -> Int { count - first }
    func tableView(_ tableView: NSTableView, objectValueFor tableColumn: NSTableColumn?, row: Int) -> Any? {
        guard bs_transfer_serial(engine) == serial,
              let pointer = bs_batch_item(engine, Int32(first + row)) else { return "" }
        var item = pointer.pointee
        let name = withUnsafePointer(to: &item.filename) {
            $0.withMemoryRebound(to: CChar.self, capacity: 256) { String(cString: $0) }
        }
        if name.hasSuffix("/") { return name + " (folder)" }
        return "\(name) · \(ByteCountFormatter.string(fromByteCount: Int64(item.total), countStyle: .file))"
    }
}

final class ClientModel: ObservableObject {
    @Published var peers: [Peer] = []
    @Published var favorites: [Peer] = []
    @Published var status = "Starting BitSkim…"
    @Published var filename = ""
    @Published var fraction = 0.0
    @Published var transferAmounts = ""
    @Published var transferSpeed = ""
    @Published var active = false
    @Published var scanning = false
    @Published var queued = 0
    @Published var queuePaused = false
    @Published var waiting = 0
    @Published var filePosition = ""
    @Published var encrypted = false
    @Published var sendLimitKiB: String
    @Published var receiveLimitKiB: String
    @Published var securityMode: Int
    private var storedPairingKey = ""
    @Published var pairingKey: String
    @Published var retroMetadata = false
    @Published var invitationOpen = false
    @Published var invitationAddress = ""
    @Published var invitationText = ""
    @Published var invitationImage: NSImage?
    @Published var invitationExpires = Date.distantPast
    @Published var resumable: Bool
    @Published var manual = false
    @Published var selected: String?
    @Published var manualIP = ""
    @Published var manualPort = String(BS_PORT)
    @Published var name: String
    @Published var visible: Bool
    @Published var receiving: Bool
    @Published var completionSound: Bool
    private var completionSerial: UInt = 0
    @Published var autoAccept: Bool
    @Published var trustedAutoAcceptOnly: Bool
    @Published var askLocation: Bool
    @Published var folder: String
    @Published var startupError = ""
    @Published var themeID: String
    @Published var keepInMenuBar: Bool
    @Published var startInMenuBar: Bool
    var revealWindow: (() -> Void)?
    var openPreferences: (() -> Void)?
    var hideWindow: (() -> Void)?
    var preferencesChanged: (() -> Void)?
    var theme: AppTheme { AppTheme.find(themeID) }
    var transportMode: Int { engine.map { Int(bs_security_mode($0)) } ?? 0 }
    private(set) var engine: OpaquePointer?
    private var timer: Timer?
    private var deciding = false
    private var decisionSerial: UInt = 0
    private var incomingAlert: NSAlert?
    private var incomingPanel: NSSavePanel?
    private var lastDisplayUpdate = Date.distantPast
    private var platformReady = false
    @Published var tools = false
    @Published var conflictPolicy = 0
    @Published var otherPairingCode = ""
    @Published var progressSummary = ""
    @Published var retainedOpen = false
    @Published var retainedReport = ""
    @Published var retainedFolder = ""
    @Published var retainedItems: [String] = []
    @Published var retainedPhase = 0
    @Published var retainedCount = 0
    private var retainedListKey = ""

    @Published var testAddress = ""
    @Published var testInterface = ""
    func configureFolders(_ client: OpaquePointer) {
        let directory = storageDirectory
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            _ = bs_folders_configure(client, directory.appendingPathComponent("folders.dat").path)
            if bs_favorites_configure(client,directory.appendingPathComponent("favorites.dat").path) == 0 { startupError = String(cString:bs_user_error(client)) }
        } catch { self.error("Could not save recent folders.") }
    }
    func recentFolder(_ incoming: Bool) -> String {
        guard let engine else { return folder }
        let value = String(cString: bs_last_folder(engine, incoming ? 1 : 0))
        return value.isEmpty ? folder : value
    }
    func testConnection() {
        guard let engine else { return }
        if bs_network_test_from(engine, testAddress, 0, testInterface) == 0 { error(String(cString: bs_user_error(engine))) }
    }
    func supportReport(_ flags: UInt32) -> String {
        guard let engine else { return "" }; var bytes=[CChar](repeating:0,count:16384)
        return bs_support_report(engine,flags,&bytes,bytes.count) != 0 ? String(cString:bytes) : ""
    }
    func recoveryReport() -> String {
        guard let engine else { return "" }; var bytes=[CChar](repeating:0,count:2048)
        _ = bs_transfer_center(engine,&bytes,bytes.count); return String(cString:bytes)
    }
    func connectionGuide() -> String {
        guard let engine else { return "" }; var bytes=[CChar](repeating:0,count:2048)
        _ = bs_connection_guide(engine,&bytes,bytes.count); return String(cString:bytes)
    }
    func diagnostics() -> String {
        guard let engine else { return startupError }
        var bytes = [CChar](repeating: 0, count: 2048); _ = bs_diagnostics(engine, &bytes, bytes.count)
        return String(cString: bytes)
    }
    var historyCount: Int { engine.map { Int(bs_history_count($0)) } ?? 0 }
    func clearHistory() { guard let engine else{return};let alert=NSAlert();alert.messageText="Clear saved transfer history?";alert.informativeText="Received files and queued transfers are kept.";alert.addButton(withTitle:"Clear history");alert.addButton(withTitle:"Cancel");if alert.runModal() == .alertFirstButtonReturn {bs_history_clear(engine);_ = bs_state_flush(engine);objectWillChange.send()} }
    var invitationAddresses: [String] {
        var first: UnsafeMutablePointer<ifaddrs>?;guard getifaddrs(&first)==0 else{return []};defer{freeifaddrs(first)};var result=Set<String>();var entry=first
        while let item=entry {defer{entry=item.pointee.ifa_next};guard let address=item.pointee.ifa_addr,address.pointee.sa_family==UInt8(AF_INET),(item.pointee.ifa_flags & UInt32(IFF_UP)) != 0,(item.pointee.ifa_flags & UInt32(IFF_LOOPBACK))==0 else{continue};var host=[CChar](repeating:0,count:Int(NI_MAXHOST));if getnameinfo(address,socklen_t(address.pointee.sa_len),&host,socklen_t(host.count),nil,0,NI_NUMERICHOST)==0{result.insert(String(cString:host))}}
        return result.sorted()
    }
    func makeInvitation() {
        guard let engine else{return};var bytes=[CChar](repeating:0,count:256)
        guard bs_invitation_create(engine,invitationAddress,&bytes,bytes.count) != 0 else{error("Enable receiving and certificate encryption, then choose a reachable LAN address.");return}
        invitationText=String(cString:bytes);invitationExpires=Date().addingTimeInterval(300)
        let filter=CIFilter.qrCodeGenerator();filter.message=Data(invitationText.utf8);filter.correctionLevel="M"
        if let output=filter.outputImage,let cg=CIContext().createCGImage(output.transformed(by:CGAffineTransform(scaleX:8,y:8)),from:output.extent.applying(CGAffineTransform(scaleX:8,y:8))){invitationImage=NSImage(cgImage:cg,size:NSSize(width:300,height:300))}
    }
    func historyText(_ index: Int) -> String {
        guard let engine else { return "" }; var bytes = [CChar](repeating: 0, count: 2048)
        _ = bs_history_text(engine, Int32(index), &bytes, bytes.count); return String(cString: bytes)
    }
    func historySerial(_ index: Int) -> UInt {guard let engine else {return 0};var item=BSHistoryItem();return bs_history_item(engine,Int32(index),&item) != 0 ? item.serial : 0}
    func retryHistory(_ serial: UInt) {
        guard let engine else { return }; let index=bs_history_find(engine,serial); if index<0 || bs_retry_history(engine, index) == 0 { error(String(cString: bs_user_error(engine))) }
    }
    func revealHistory(_ serial: UInt) {
        guard let engine else { return }; var item = BSHistoryItem()
        let index=bs_history_find(engine,serial);guard index>=0 && bs_history_item(engine, index, &item) != 0 else { return }
        let url = URL(fileURLWithPath: text(item.path))
        if FileManager.default.fileExists(atPath: url.path) { NSWorkspace.shared.activateFileViewerSelecting([url]) }
    }
    var verificationCode: String {
        guard let engine else { return "" }; var bytes = [CChar](repeating: 0, count: 20)
        return bs_pairing_code(engine, &bytes) != 0 ? String(cString: bytes) : ""
    }
    var trustedDevice: Bool { engine.map { bs_trust_status($0) == 1 } ?? false }
    func trustDevice() {
        guard let engine else { return }
        if bs_trust_current(engine, otherPairingCode.uppercased()) == 0 { error(String(cString: bs_user_error(engine))) }
        else { otherPairingCode = ""; objectWillChange.send() }
    }
    func forgetDevice() {
        guard let engine else { return }; let alert = NSAlert()
        alert.messageText = "Forget this device’s saved identity?"
        alert.informativeText = "Compare verification codes again before trusting it in the future."
        alert.addButton(withTitle: "Forget"); alert.addButton(withTitle: "Cancel")
        if alert.runModal() == .alertFirstButtonReturn { _ = bs_forget_current(engine); objectWillChange.send() }
    }
    private let defaults: UserDefaults
    private let storageDirectory: URL

    init(defaults: UserDefaults = .standard, storageDirectory: URL? = nil) {
        self.defaults = defaults
        self.storageDirectory = storageDirectory ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("BitSkim", isDirectory: true)
        retroMetadata = defaults.bool(forKey: "retroMetadata")
        sendLimitKiB = defaults.string(forKey: "sendLimitKiB") ?? "0"
        receiveLimitKiB = defaults.string(forKey: "receiveLimitKiB") ?? "0"
        securityMode = (defaults.object(forKey: "securityMode") as? Int) ?? 1
        pairingKey = defaults.string(forKey: "pairingKey") ?? ""
        resumable = defaults.object(forKey: "resumable") as? Bool ?? true
        themeID = AppTheme.find(defaults.string(forKey: "theme") ?? "mocha").id
        keepInMenuBar = defaults.object(forKey: "keepInMenuBar") as? Bool ?? true
        startInMenuBar = defaults.bool(forKey: "startInMenuBar")
        name = defaults.string(forKey: "name") ?? ProcessInfo.processInfo.hostName
        visible = defaults.object(forKey: "visible") as? Bool ?? true
        receiving = defaults.object(forKey: "receiving") as? Bool ?? true
        autoAccept = defaults.bool(forKey: "autoAccept")
        trustedAutoAcceptOnly = defaults.object(forKey: "trustedAutoAcceptOnly") as? Bool ?? true
        completionSound = defaults.bool(forKey: "completionSound")
        askLocation = defaults.object(forKey: "askLocation") as? Bool ?? true
        folder = defaults.string(forKey: "folder") ?? FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0].path
        if startInMenuBar { keepInMenuBar = true }
        let id = defaults.string(forKey: "installationID") ?? UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
        defaults.set(id, forKey: "installationID")
        var keyStoreReady = true
        do {
            let account = self.storageDirectory.standardizedFileURL.path
            if let saved = try PairingKeyStore.load(account) { pairingKey = saved }
            else if !pairingKey.isEmpty { try PairingKeyStore.save(pairingKey, account: account) }
            storedPairingKey = pairingKey
            defaults.removeObject(forKey: "pairingKey")
        } catch { startupError = "Cannot access the saved pairing key in Keychain. Unlock your login keychain and retry."; keyStoreReady = false }
        platformReady = bs_platform_init() != 0
        if platformReady && keyStoreReady { engine = bs_create_app(wireName, "macOS", id, visible ? 1 : 0, receiving ? 1 : 0) }
        if let engine {
            configureFolders(engine)

        }
        if let engine {
            let directory = self.storageDirectory.appendingPathComponent("Trust", isDirectory: true)
            do { try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
                if bs_trust_configure(engine, directory.path) == 0 { startupError = "Cannot initialize saved device identities." }
            } catch { startupError = "Cannot open the device trust folder: \(error.localizedDescription)" }
            if bs_security_configure(engine, Int32(securityMode), pairingKey) == 0 {
                startupError = String(cString: bs_user_error(engine))
                bs_destroy(engine); self.engine = nil
            }
            if self.engine != nil {
            let saved = self.storageDirectory
            do { try FileManager.default.createDirectory(at: saved, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
                if bs_state_configure(engine,saved.appendingPathComponent("transfers.dat").path)==0 { startupError=String(cString:bs_state_error(engine)) }
            } catch { startupError=error.localizedDescription }
                var up: UInt = 0, down: UInt = 0
                if bs_limit_parse(sendLimitKiB,&up) == 0 || bs_limit_parse(receiveLimitKiB,&down) == 0 {sendLimitKiB="0";receiveLimitKiB="0";up=0;down=0}
                bs_limits_configure(engine,up,down)
                bs_metadata_enable(engine,retroMetadata ? 1 : 0); bs_resume_enable(engine, resumable ? 1 : 0); bs_batch_enable(engine, 1) }
        }
        if engine == nil {
            if startupError.isEmpty { startupError = "Cannot listen on port \(BS_PORT). Close any other BitSkim instance, then reopen the app." }
            status = startupError
        }
        timer = Timer(timeInterval: 0.02, repeats: true) { [weak self] _ in self?.tick() }
        RunLoop.main.add(timer!, forMode: .common)
    }
    deinit {
        timer?.invalidate()
        if let engine { bs_destroy(engine) }
        if platformReady { bs_platform_cleanup() }
    }
    var wireName: String {
        let clean = name.unicodeScalars.filter { $0.value >= 32 && $0.value != 127 }
        var result = String(String.UnicodeScalarView(clean))
        while result.utf8.count > 63 { result.removeLast() }
        return result.isEmpty ? "BitSkim" : result
    }
    func savePreferences() {
        var up: UInt = 0, down: UInt = 0
        guard bs_limit_parse(sendLimitKiB, &up) != 0, bs_limit_parse(receiveLimitKiB, &down) != 0 else { error("Speed limits: enter 0–1048575 KiB/s. Zero means Unlimited."); return }
        if !active && queued == 0 {
            guard pairingKey.isEmpty || (pairingKey.utf8.count == 64 && pairingKey.utf8.allSatisfy({ (48...57).contains($0) || (65...70).contains($0) || (97...102).contains($0) })) else { error("Use an empty pairing key or exactly 64 hexadecimal characters."); return }
            do { if pairingKey != storedPairingKey { try PairingKeyStore.save(pairingKey, account: storageDirectory.standardizedFileURL.path); storedPairingKey = pairingKey }; defaults.removeObject(forKey: "pairingKey") }
            catch { self.error("Could not save the pairing key in Keychain. Preferences were not saved."); return }
        }
        if engine == nil && platformReady {
            let candidate = bs_create_app(wireName, "macOS", defaults.string(forKey: "installationID")!, visible ? 1 : 0, receiving ? 1 : 0)
            if let candidate {
                configureFolders(candidate)
                if bs_security_configure(candidate, Int32(securityMode), pairingKey) == 0 {
                    let message = String(cString: bs_user_error(candidate)); bs_destroy(candidate); error(message); return
                }
                engine = candidate; bs_batch_enable(candidate, 1); startupError = ""
            }
        }
        if let engine, !active, queued == 0 {
            guard bs_security_configure(engine, Int32(securityMode), pairingKey) != 0 else {
                error(String(cString: bs_user_error(engine))); return
            }
            bs_resume_enable(engine, resumable ? 1 : 0)
            defaults.set(securityMode, forKey: "securityMode")
            defaults.set(resumable, forKey: "resumable")
        }
        if let engine {bs_limits_configure(engine,up,down);if !active {bs_metadata_enable(engine,retroMetadata ? 1 : 0)}}
        defaults.set(retroMetadata,forKey:"retroMetadata")
        defaults.set(sendLimitKiB, forKey: "sendLimitKiB"); defaults.set(receiveLimitKiB, forKey: "receiveLimitKiB")
        defaults.set(name, forKey: "name"); defaults.set(visible, forKey: "visible")
        defaults.set(completionSound, forKey: "completionSound")
        defaults.set(receiving, forKey: "receiving"); defaults.set(autoAccept, forKey: "autoAccept"); defaults.set(trustedAutoAcceptOnly, forKey: "trustedAutoAcceptOnly")
        defaults.set(askLocation, forKey: "askLocation"); defaults.set(folder, forKey: "folder")
        if startInMenuBar { keepInMenuBar = true }
        defaults.set(themeID, forKey: "theme")
        defaults.set(keepInMenuBar, forKey: "keepInMenuBar")
        defaults.set(startInMenuBar, forKey: "startInMenuBar")
        if let engine { bs_configure(engine, wireName, visible ? 1 : 0, receiving ? 1 : 0) }
        preferencesChanged?()
    }
    private func byteSize(_ value: UInt) -> String {
        if value < 1024 { return "\(value) B" }
        if value < 1048576 { return String(format: "%.1f KiB", Double(value) / 1024) }
        if value < 1073741824 { return String(format: "%.1f MiB", Double(value) / 1048576) }
        return String(format: "%.2f GiB", Double(value) / 1073741824)
    }
    private func tick() {
        guard let engine else { return }
        bs_service(engine, 4)
        let current = bs_status(engine)!.pointee
        let currentSerial = bs_transfer_serial(engine)
        if deciding && (current.awaiting_decision == 0 || currentSerial != decisionSerial) {
            if let alert = incomingAlert {
                if let parent = alert.window.sheetParent { parent.endSheet(alert.window, returnCode: .abort) }
                else if NSApp.modalWindow === alert.window { NSApp.abortModal(); alert.window.orderOut(nil) }
            }
            incomingPanel?.cancel(nil)
            incomingAlert = nil; incomingPanel = nil; deciding = false
        }
        if current.awaiting_decision != 0 && !deciding {
            deciding = true; decisionSerial = currentSerial
            let peer = text(current.peer_name), address = text(current.peer_address)
            let file = text(current.filename), size = current.total
            DispatchQueue.main.async { [weak self] in
                guard let self, self.offerMatches(currentSerial) else { return }
                self.incoming(peer: peer, address: address, file: file, size: size)
            }
        }
        let now = Date()
        guard now.timeIntervalSince(lastDisplayUpdate) >= 0.2 else { return }
        lastDisplayUpdate = now
        refreshRetained()
        if bs_completion_notice(engine, &completionSerial) != 0 && completionSound { NSSound.beep() }
        queued = Int(bs_queue_count(engine)); waiting = Int(bs_queue_waiting(engine)); queuePaused = bs_queue_paused(engine) != 0
        scanning = bs_queue_scanning(engine) != 0
        encrypted = bs_transfer_encrypted(engine) != 0
        var snapshot = bs_status(engine)!.pointee
        var recovery = BSRecoveryProgress(); let checking = bs_recovery_progress(engine,&recovery) != 0 && recovery.phase == 2
        if checking { snapshot.transferred = recovery.checked_bytes; snapshot.total = recovery.check_total }
        var position: UInt = 0, count: UInt = 0
        bs_queue_progress(engine, &position, &count)
        if snapshot.active != 0 && snapshot.incoming != 0 && (bs_batch_count(engine) > 1 || bs_batch_is_tree(engine) != 0) {
            filePosition = "File \(bs_batch_index(engine) + 1)/\(bs_batch_count(engine))"
            waiting = Int(bs_batch_count(engine) - bs_batch_index(engine) - 1)
        } else { filePosition = snapshot.active != 0 && snapshot.incoming == 0 && queued > 0 ? "File \(position)/\(count)" : "" }
        var report = [CChar](repeating: 0, count: 256)
        _ = bs_progress_summary(engine, &report, report.count)
        let summaryText = String(cString: report)
        if progressSummary != summaryText { progressSummary = summaryText }
        let code = verificationCode
        let nextStatus = String(cString: bs_user_status(engine)) + (snapshot.active != 0 && !code.isEmpty ? " · Verify: " + code : ""), nextFilename = text(snapshot.filename)
        let nextActive = snapshot.active != 0
        let nextFraction = snapshot.total == 0 ? 0 : Double(snapshot.transferred) / Double(snapshot.total)
        if status != nextStatus { status = nextStatus }
        if filename != nextFilename { filename = nextFilename }
        if active != nextActive { active = nextActive }
        if fraction != nextFraction { fraction = nextFraction }
        let done = min(snapshot.transferred, snapshot.total)
        let amounts = (checking ? "Checked " : "") + "\(byteSize(done)) / \(byteSize(snapshot.total)) · \(Int(nextFraction * 100))% · \(byteSize(snapshot.total - done)) left"
        let speed = byteSize(bs_transfer_rate(engine)) + "/s"
        if transferAmounts != amounts { transferAmounts = amounts }
        if transferSpeed != speed { transferSpeed = speed }
        var found: [Peer] = []
        for index in 0..<bs_peer_count(engine) {
            let p = bs_peer(engine, index)!.pointee
            var summary = [CChar](repeating: 0, count: 512)
            _ = bs_peer_summary(engine, text(p.id), &summary, summary.count)
            let limits = String(cString: summary)
            found.append(Peer(id: text(p.id) + ":" + text(p.address), name: text(p.name), platform: text(p.platform), address: text(p.address), port: p.port, features: bs_peer_features(engine, text(p.id)), receiverLimits: limits))
        }
        found.sort { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
        if peers != found { peers = found }
        let saved = (0..<Int(bs_favorite_count(engine))).compactMap { index -> Peer? in
            var p=BSPeer(); guard bs_favorite_item(engine,Int32(index),&p) != 0 else{return nil}
            let identity=text(p.id),address=text(p.address)
            return Peer(id:identity.isEmpty ? "favorite:\(index)" : identity+":"+address,name:text(p.name),platform:text(p.platform),address:address,port:p.port,favoriteIndex:index,receiverLimits:"Saved address; availability and identity are checked when connecting")
        }
        if favorites != saved { favorites=saved }
    }

    var computers: [PeerComputer] { PeerComputer.grouped(peers) }

    func refresh() { if let engine { bs_refresh(engine) } }
    func cancel() { if let engine { bs_cancel(engine) } }
    func applyTheme(_ id: String) { themeID = AppTheme.find(id).id; savePreferences() }
    func error(_ message: String) {
        revealWindow?()
        let alert = NSAlert(); alert.messageText = "BitSkim"; alert.informativeText = message
        alert.addButton(withTitle: "OK")
        var actions: [Int] = []
        if let engine, message == String(cString: bs_user_error(engine)) {
            let mask = bs_error_actions(engine)
            if mask & UInt32(BS_ERROR_RETRY) != 0 { actions.append(1); alert.addButton(withTitle: "Retry") }
            if mask & UInt32(BS_ERROR_TEST_CONNECTION) != 0 { actions.append(2); alert.addButton(withTitle: "Test connection") }
            if mask & UInt32(BS_ERROR_OPEN_FOLDER) != 0 { actions.append(3); alert.addButton(withTitle: "Open folder") }
        }
        let failedEngine = engine
        let serial = engine.map { bs_transfer_serial($0) }
        let respond: (NSApplication.ModalResponse) -> Void = { [weak self] response in
            guard let self, let engine = self.engine, engine == failedEngine, serial == bs_transfer_serial(engine) else { return }
            let index = response.rawValue - NSApplication.ModalResponse.alertFirstButtonReturn.rawValue - 1
            guard index >= 0, index < actions.count else { return }
            switch actions[index] {
            case 1: if bs_error_retry(engine) == 0 { self.error(String(cString: bs_user_error(engine))) }
            case 2: self.testConnection()
            case 3: let path = String(cString: bs_last_folder(engine, 1)); if !path.isEmpty { NSWorkspace.shared.open(URL(fileURLWithPath: path, isDirectory: true)) }
            default: break
            }
        }
        if let window = NSApp.keyWindow { alert.beginSheetModal(for: window, completionHandler: respond) }
        else { respond(alert.runModal()) }
    }
    func generateKey() {
        var bytes = [CChar](repeating: 0, count: 65)
        if bs_generate_pairing_key(&bytes) != 0 { pairingKey = String(cString: bytes) }
    }
    func saveFavorite(_ peer: Peer) {
        guard let engine else{return};var saved=BSPeer()
        func store<T>(_ value:String,_ field:inout T){withUnsafeMutableBytes(of:&field){buffer in let bytes=Array(value.utf8);for i in buffer.indices {buffer[i]=0};for (i,byte) in bytes.prefix(buffer.count-1).enumerated(){buffer[i]=byte}}}
        store(peer.id.count>32 ? String(peer.id.prefix(32)) : "",&saved.id);store(peer.name,&saved.name);store(peer.platform,&saved.platform);store(peer.address,&saved.address);saved.port=peer.port
        if bs_favorite_put(engine,&saved)==0 {error(String(cString:bs_user_error(engine)))}
    }
    func favoriteComputer(_ computer:PeerComputer){chooseEndpoint(computer){[weak self] peer in self?.saveFavorite(peer)}}
    func saveManualFavorite(){guard let port=UInt16(manualPort),port>0 else{error("Enter a valid port.");return};saveFavorite(Peer(id:"manual",name:manualIP,platform:"Manual connection",address:manualIP,port:port))}
    func removeFavorite(_ peer:Peer){guard let engine,let index=peer.favoriteIndex else{return};if bs_favorite_remove(engine,Int32(index))==0 {error(String(cString:bs_user_error(engine)))}}
    func send(_ url: URL, to peer: Peer) {
        guard let engine else { error(startupError); return }
        guard securityMode == transportMode else { error("Save your encryption preferences before sending."); return }
        guard bs_status(engine)!.pointee.active == 0, bs_queue_scanning(engine) == 0 else { error("A transfer is already in progress."); return }
        let wasPaused = bs_queue_count(engine) > 0 && bs_queue_paused(engine) != 0
        let result: Int32
        if let index=peer.favoriteIndex {result=bs_queue_favorite(engine,Int32(index),url.path)}
        else if peer.id.count > 32 { result = bs_queue_peer_address(engine, String(peer.id.prefix(32)), peer.address, peer.port, url.path) }
        else { result = bs_queue_address(engine, peer.address, peer.port, url.path) }
        if result == 0 { error(String(cString: bs_user_error(engine))) }
        else if !wasPaused { bs_queue_continue(engine) }
    }
    func chooseFile(for peer: Peer) {
        revealWindow?()
        let panel = NSOpenPanel(); panel.canChooseDirectories = true; panel.canChooseFiles = true; panel.treatsFilePackagesAsDirectories = true; panel.allowsMultipleSelection = true
        panel.directoryURL = URL(fileURLWithPath: recentFolder(false))
        panel.message = "Choose a file or directory to send to \(peer.name) at \(peer.endpointLabel)"
        panel.begin { [weak self] response in if response == .OK { for url in panel.urls { self?.send(url, to: peer) } } }
    }
    func sendSelected() {
        guard let peer = peers.first(where: { $0.id == selected }) else { return }
        chooseFile(for: peer)
    }
    func sendManual() {
        guard let port = UInt16(manualPort), port > 0 else { error("Enter a port between 1 and 65535."); return }
        let ip = manualIP.trimmingCharacters(in: .whitespacesAndNewlines)
        let parts = ip.split(separator: ".", omittingEmptySubsequences: false)
        guard parts.count == 4, parts.allSatisfy({ UInt8($0) != nil }) else { error("Enter an IPv4 address, such as 192.168.1.20."); return }
        chooseFile(for: Peer(id: ip, name: ip, platform: "Manual connection", address: ip, port: port))
    }
    func drop(_ providers: [NSItemProvider], on peer: Peer) -> Bool {
        guard !providers.isEmpty else { return false }
        let group = DispatchGroup()
        var files = [URL?](repeating: nil, count: providers.count)
        for (index, provider) in providers.enumerated() {
            group.enter()
            provider.loadItem(forTypeIdentifier: UTType.fileURL.identifier, options: nil) { value, _ in
                var file = value as? URL
                if let data = value as? Data { file = URL(dataRepresentation: data, relativeTo: nil) }
                DispatchQueue.main.async { files[index] = file; group.leave() }
            }
        }
        group.notify(queue: .main) { [weak self] in
            guard let self else { return }
            guard files.allSatisfy({ $0 != nil }) else { self.error("Could not read every dropped item."); return }
            for file in files.compactMap({ $0 }) { self.send(file, to: peer) }
        }
        return true
    }
    private func chooseEndpoint(_ computer: PeerComputer, completion: @escaping (Peer) -> Void) {
        guard !computer.endpoints.isEmpty else { return }
        if computer.endpoints.count == 1 { completion(computer.endpoints[0]); return }
        revealWindow?()
        let alert = NSAlert(); alert.messageText = "Choose an address for " + computer.name
        alert.informativeText = "This computer advertises several network interfaces. Choose the address reachable from this Mac; the device identity is checked before sending."
        let menu = NSPopUpButton(frame: NSRect(x: 0, y: 0, width: 360, height: 28))
        menu.addItems(withTitles: computer.endpoints.map { $0.endpointLabel }); alert.accessoryView = menu
        alert.addButton(withTitle: "Continue"); alert.addButton(withTitle: "Cancel")
        let decide: (NSApplication.ModalResponse) -> Void = { [weak self] response in
            guard response == .alertFirstButtonReturn, computer.endpoints.indices.contains(menu.indexOfSelectedItem) else { return }
            let peer = computer.endpoints[menu.indexOfSelectedItem]; self?.selected = peer.id; DispatchQueue.main.async { completion(peer) }
        }
        if let window = NSApp.windows.first(where: { $0.identifier?.rawValue == "BitSkimMain" }) { alert.beginSheetModal(for: window, completionHandler: decide) }
        else { decide(alert.runModal()) }
    }
    func chooseFiles(for computer: PeerComputer) { chooseEndpoint(computer) { [weak self] peer in self?.chooseFile(for: peer) } }
    func drop(_ providers: [NSItemProvider], on computer: PeerComputer) -> Bool {
        guard !providers.isEmpty else { return false }
        chooseEndpoint(computer) { [weak self] peer in _ = self?.drop(providers, on: peer) }
        return true
    }
    private var automaticallyAcceptCurrent: Bool {
        guard let engine else { return false }
        return autoAccept && (!trustedAutoAcceptOnly || bs_trust_status(engine) == 1)
    }
    private func offerMatches(_ serial: UInt) -> Bool {
        guard let engine else { return false }
        let state = bs_status(engine)!.pointee
        return bs_transfer_serial(engine) == serial && state.incoming != 0 && state.awaiting_decision != 0
    }
    private func presentIncomingAlert(_ alert: NSAlert, serial: UInt, decision: @escaping (NSApplication.ModalResponse) -> Void) {
        guard offerMatches(serial), incomingAlert === alert else { return }
        // Finish dismissing SwiftUI sheets before attaching approval to the main window.
        tools = false; manual = false
        revealWindow?()
        guard let window = NSApp.windows.first(where: { $0.identifier?.rawValue == "BitSkimMain" }) else {
            decision(alert.runModal()); return
        }
        if window.attachedSheet != nil {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { [weak self] in
                self?.presentIncomingAlert(alert, serial: serial, decision: decision)
            }
            return
        }
        alert.beginSheetModal(for: window, completionHandler: decision)
    }
    private func incoming(peer: String, address: String, file: String, size: UInt) {
        guard let engine, bs_status(engine)!.pointee.awaiting_decision != 0 else { return }
        let serial = bs_transfer_serial(engine)
        NSApp.requestUserAttention(.informationalRequest)
        if (bs_batch_count(engine) > 1 || bs_batch_is_tree(engine) != 0) { incomingBatch(peer: peer); return }
        if automaticallyAcceptCurrent { chooseDestination(file, serial: serial); return }
        revealWindow?()
        let alert = NSAlert(); alert.messageText = "\(peer) wants to send a file"
        alert.informativeText = "\(file) · \(ByteCountFormatter.string(fromByteCount: Int64(size), countStyle: .file))\nFrom \(address)\n\n\(bs_transfer_encrypted(engine) != 0 ? "Encrypted; verify the device in Transfer tools." : "This transfer is unencrypted.") Computer names are not verified."
        let policy = NSPopUpButton(frame: NSRect(x: 0, y: 0, width: 360, height: 26))
        policy.addItems(withTitles: ["Existing files: Rename safely", "Existing files: Skip", "Existing files: Replace"])
        policy.selectItem(at: conflictPolicy); alert.accessoryView = policy
        alert.addButton(withTitle: "Accept"); alert.addButton(withTitle: "Decline")
        var report = [CChar](repeating: 0, count: 256)
        _ = bs_progress_summary(engine, &report, report.count)
        let summaryText = String(cString: report)
        if progressSummary != summaryText { progressSummary = summaryText }
        let code = verificationCode
        if !code.isEmpty && !trustedDevice {
            alert.informativeText += "\n\nCompare with the sender: " + code + "\nChoose Accept & Trust only if both screens show the same full code."
            alert.addButton(withTitle: "Accept & Trust")
        }
        let decision: (NSApplication.ModalResponse) -> Void = { [weak self] response in
            guard let self, let engine = self.engine, self.offerMatches(serial) else { return }
            self.conflictPolicy = policy.indexOfSelectedItem; bs_conflict_policy(engine, Int32(self.conflictPolicy))
            if response == .alertThirdButtonReturn {
                if bs_trust_current(engine, code) == 0 { let reason = String(cString: bs_user_error(engine)); bs_decline(engine); self.error(reason); return }
                self.chooseDestination(file, serial: serial)
            } else if response == .alertFirstButtonReturn { self.chooseDestination(file, serial: serial) } else { bs_decline(engine) }
        }
        incomingAlert = alert
        presentIncomingAlert(alert, serial: serial, decision: decision)
    }
    func reviewRetainedFiles() {
        guard engine != nil, !active, queued == 0 else { error("Finish or clear queued transfers first."); return }
        let panel = NSOpenPanel(); panel.canChooseFiles = false; panel.canChooseDirectories = true; panel.allowsMultipleSelection = false
        panel.title = "Review retained partial files"; panel.prompt = "Review"; panel.message = "Choose a receive folder. Only recognized BitSkim checkpoint pairs can be removed; completed files are kept."
        panel.directoryURL = URL(fileURLWithPath: recentFolder(true))
        panel.begin { [weak self] response in
            guard let self, response == .OK, let folder = panel.url, let engine = self.engine else { return }
            if bs_retained_scan(engine,folder.path) == 0 { self.error(String(cString:bs_user_error(engine))); return }
            self.retainedFolder = folder.path; self.retainedListKey = ""; self.retainedOpen = true; self.refreshRetained()
        }
    }
    func refreshRetained() {
        guard retainedOpen, let engine else { return }; var bytes = [CChar](repeating:0,count:1024)
        _ = bs_retained_summary(engine,&bytes,bytes.count); let report=String(cString:bytes);if retainedReport != report { retainedReport=report }
        let phase=Int(bs_retained_phase(engine)), count=Int(bs_retained_count(engine));if retainedPhase != phase { retainedPhase=phase };if retainedCount != count { retainedCount=count }
        let key="\(bs_retained_serial(engine)):\(phase):\(count)"
        if key != retainedListKey && phase != 1 && phase != 3 {
            retainedListKey=key;retainedItems=(0..<count).compactMap { index in var item=BSRetainedItem();guard bs_retained_item(engine,Int32(index),&item) != 0 else{return nil};return text(item.path)+" · \(byteSize(item.bytes))"+(item.removed==1 ? " · Removed" : item.removed == -2 ? " · Not fully removed" : item.removed<0 ? " · Kept (changed or locked)" : "") }
        }
    }
    func removeRetainedFiles() {
        guard let engine, retainedPhase == 2, retainedCount > 0 else { return };let serial=bs_retained_serial(engine)
        let alert=NSAlert();alert.messageText="Remove these \(retainedCount) partial files?";alert.informativeText=retainedReport+"\nYou will lose their resume progress. Completed files are kept. Changed or locked checkpoints are preserved.";alert.addButton(withTitle:"Keep files");alert.addButton(withTitle:"Remove reviewed partials")
        if alert.runModal() == .alertSecondButtonReturn { if bs_retained_remove(engine,serial) == 0 { error(String(cString:bs_user_error(engine))) };refreshRetained() }
    }
    func closeRetainedFiles() { if let engine { bs_retained_close(engine) };retainedOpen=false;retainedItems=[] }
    private func spaceReport(_ destination: String, collection: Bool) -> String {
        guard let engine else { return "" };var bytes=[CChar](repeating:0,count:256)
        _ = bs_destination_space_report(engine,destination,collection ? 1 : 0,&bytes,bytes.count);return String(cString:bytes)
    }
    private func previewDestination(_ url:URL,resume:Bool,serial:UInt,completion:@escaping ()->Void){
        guard let engine,offerMatches(serial) else{return}
        guard bs_preflight_begin(engine,url.path,resume ? 1:0) != 0 else{let reason=String(cString:bs_user_error(engine));bs_decline(engine);error(reason);return}
        let state=DestinationPreviewState(engine:engine,serial:serial,total:Int(bs_batch_count(engine)-bs_batch_index(engine)))
        let alert=NSAlert();alert.messageText="Review destination changes";alert.informativeText=url.path
        let host=NSHostingView(rootView:DestinationPreviewRows(state:state,theme:theme));host.frame=NSRect(x:0,y:0,width:620,height:380);alert.accessoryView=host
        alert.addButton(withTitle:resume ? "Verify and resume":"Receive collection");alert.addButton(withTitle:"Decline");alert.buttons[0].isEnabled=false
        var scanner:Timer?
        scanner=Timer.scheduledTimer(withTimeInterval:0.1,repeats:true){[weak self] timer in
            guard self?.offerMatches(serial)==true else{timer.invalidate();if let parent=alert.window.sheetParent{parent.endSheet(alert.window,returnCode:.abort)};return}
            state.refresh();alert.buttons[0].isEnabled=state.ready
        }
        incomingAlert=alert
        presentIncomingAlert(alert,serial:serial){[weak self,state] response in
            scanner?.invalidate();guard let self,self.offerMatches(serial) else{return}
            if response == .alertFirstButtonReturn && state.ready {completion()}else{bs_decline(engine)}
        }
    }
    private func incomingBatch(peer: String) {
        guard let engine else { return }
        bs_conflict_policy(engine, Int32(conflictPolicy))
        let serial = bs_transfer_serial(engine)
        let first = Int(bs_batch_index(engine)), count = Int(bs_batch_count(engine))
        var recoverExisting = false
        let receive: (URL) -> Void = { [weak self] url in
            guard let self, let engine = self.engine, bs_transfer_serial(engine) == serial,
                  bs_status(engine)!.pointee.awaiting_decision != 0 else { return }
            let accept: ()->Void = { [weak self] in
                if (recoverExisting ? bs_accept_batch_resume(engine,url.path) : bs_accept_batch(engine,url.path)) == 0 {let reason=String(cString:bs_user_error(engine));bs_decline(engine);self?.error(reason)}
            }
            if self.automaticallyAcceptCurrent { accept() }
            else { self.previewDestination(url,resume:recoverExisting,serial:serial,completion:accept) }
        }
        let choose: () -> Void = { [weak self] in
            guard let self, let engine = self.engine, bs_transfer_serial(engine) == serial,
                  bs_status(engine)!.pointee.awaiting_decision != 0 else { return }
            if !self.askLocation { receive(URL(fileURLWithPath: self.recentFolder(true))); return }
            let panel = NSOpenPanel(); panel.canChooseFiles = false; panel.canChooseDirectories = true
            panel.allowsMultipleSelection = false; panel.title = "Save all incoming files"; panel.prompt = "Receive all"
            panel.message = recoverExisting ? "Choose the parent of the existing folder. Matching files are verified, partial files resumed, and differences stop the job. Unlisted files are kept." : "The hierarchy is preserved in a new folder; existing roots are kept. " + self.spaceReport(self.folder, collection: true)
            panel.directoryURL = URL(fileURLWithPath: self.recentFolder(true))
            self.incomingPanel = panel
            panel.begin { response in
                guard let engine = self.engine, self.offerMatches(serial) else { return }
                if response == .OK, let url = panel.url { receive(url) } else { bs_decline(engine) }
            }
        }
        if automaticallyAcceptCurrent { choose(); return }
        revealWindow?()
        var summary = [CChar](repeating: 0, count: 180); _ = bs_batch_summary(engine, &summary, summary.count)
        let alert = NSAlert(); alert.messageText = "\(peer): \(String(cString: summary))"
        let source = CollectionTable(engine: engine, first: first, count: count)
        let table = NSTableView(frame: NSRect(x: 0, y: 0, width: 460, height: 220))
        let column = NSTableColumn(identifier: NSUserInterfaceItemIdentifier("file"))
        column.width = 440; column.title = "Files"; table.addTableColumn(column)
        table.dataSource = source; table.rowHeight = 24
        let scroll = NSScrollView(frame: NSRect(x: 0, y: 0, width: 460, height: 220))
        scroll.hasVerticalScroller = true; scroll.documentView = table
        let policy = NSPopUpButton(frame: NSRect(x: 0, y: 228, width: 460, height: 26))
        policy.addItems(withTitles: ["Existing files: Rename safely", "Existing files: Skip", "Existing files: Replace"])
        policy.selectItem(at: conflictPolicy)
        let recovery = NSButton(checkboxWithTitle: "Resume existing folder: verify matches; stop on differences", target: nil, action: nil)
        recovery.frame = NSRect(x: 0, y: 262, width: 460, height: 28); recovery.isEnabled = bs_batch_can_resume(engine) != 0
        let accessory = NSView(frame: NSRect(x: 0, y: 0, width: 460, height: 294))
        accessory.addSubview(scroll); accessory.addSubview(policy); accessory.addSubview(recovery); alert.accessoryView = accessory
        alert.informativeText = spaceReport(folder, collection: true) + "\nAccepting applies only to this list. Choose one folder for all files. Existing files use the session conflict policy in Transfer tools. Sender names are unverified."
        alert.addButton(withTitle: "Accept all"); alert.addButton(withTitle: "Decline")
        var report = [CChar](repeating: 0, count: 256)
        _ = bs_progress_summary(engine, &report, report.count)
        let summaryText = String(cString: report)
        if progressSummary != summaryText { progressSummary = summaryText }
        let code = verificationCode
        if !code.isEmpty && !trustedDevice { alert.informativeText += "\nCompare with the sender: " + code + "\nTrust only if both full codes match."; alert.addButton(withTitle: "Accept all & Trust") }
        let decision: (NSApplication.ModalResponse) -> Void = { [weak self, source] response in
            _ = source // Keep the lazy table source alive for the approval sheet.
            guard let engine = self?.engine, bs_transfer_serial(engine) == serial,
                  bs_status(engine)!.pointee.awaiting_decision != 0 else { return }
            recoverExisting = recovery.isEnabled && recovery.state == .on
            self?.conflictPolicy = policy.indexOfSelectedItem; bs_conflict_policy(engine, Int32(policy.indexOfSelectedItem))
            if response == .alertThirdButtonReturn {
                if bs_trust_current(engine, code) == 0 { let reason = String(cString: bs_user_error(engine)); bs_decline(engine); self?.error(reason); return }; choose()
            } else if response == .alertFirstButtonReturn { choose() } else { bs_decline(engine) }
        }
        incomingAlert = alert
        presentIncomingAlert(alert, serial: serial, decision: decision)
    }
    private func uniqueURL(_ url: URL) -> URL {
        if !FileManager.default.fileExists(atPath: url.path) { return url }
        let parent = url.deletingLastPathComponent(), ext = url.pathExtension
        let base = url.deletingPathExtension().lastPathComponent
        for n in 1...9999 {
            let candidate = parent.appendingPathComponent(base + " (\(n))" + (ext.isEmpty ? "" : "." + ext))
            if !FileManager.default.fileExists(atPath: candidate.path) { return candidate }
        }
        return parent.appendingPathComponent(UUID().uuidString + "-" + url.lastPathComponent)
    }
    private func accept(_ url: URL, serial: UInt) {
        guard let engine, offerMatches(serial) else { return }
        bs_conflict_policy(engine, Int32(conflictPolicy))
        var destination = url
        if FileManager.default.fileExists(atPath: url.path) {
            switch conflictPolicy {
            case 1: if bs_skip_incoming(engine) == 0 { error(String(cString: bs_user_error(engine))) }; return
            case 2: if bs_accept_conflict(engine, url.path) == 0 { error(String(cString: bs_user_error(engine))) }; return
            default: destination = uniqueURL(url)
            }
        }
        var restart: Int32 = 0
        if bs_resume_available(engine, destination.path) == 1 {
            let alert = NSAlert(); alert.messageText = "Resume interrupted file?"
            alert.informativeText = "BitSkim will check the retained data against the sender before continuing. Restart discards this file’s checkpoint."
            alert.addButton(withTitle: "Resume"); alert.addButton(withTitle: "Restart"); alert.addButton(withTitle: "Cancel")
            incomingAlert = alert
            let answer = alert.runModal()
            guard offerMatches(serial) else { return }
            if answer == .alertThirdButtonReturn { bs_decline(engine); return }
            if answer == .alertSecondButtonReturn { restart = 1 }
        }
        if bs_accept_resumable(engine, destination.path, restart) == 0 {
            let reason = String(cString: bs_user_error(engine)); bs_decline(engine); error(reason)
        }
    }
    private func chooseDestination(_ file: String, serial: UInt) {
        guard offerMatches(serial) else { return }
        if !askLocation {
            var isDirectory: ObjCBool = false
            if FileManager.default.fileExists(atPath: folder, isDirectory: &isDirectory), isDirectory.boolValue,
               FileManager.default.isWritableFile(atPath: folder) {
                accept(URL(fileURLWithPath: folder).appendingPathComponent(file), serial: serial); return
            }
        }
        revealWindow?()
        let panel = NSSavePanel(); panel.nameFieldStringValue = file
        panel.title = "Save incoming file"; panel.prompt = "Receive"
        panel.message = spaceReport(URL(fileURLWithPath: folder).appendingPathComponent(file).path, collection: false)
        panel.message += "\nExisting files use the conflict policy in Transfer tools; Rename is the default."
        panel.directoryURL = URL(fileURLWithPath: folder)
        incomingPanel = panel
        panel.begin { [weak self] response in
            guard let self, let engine = self.engine, self.offerMatches(serial) else { return }
            if response == .OK, let url = panel.url { self.accept(url, serial: serial) }
            else { bs_decline(engine) }
        }
    }
    func chooseFolder() {
        let panel = NSOpenPanel(); panel.canChooseFiles = false; panel.canChooseDirectories = true
        panel.prompt = "Use folder"; panel.directoryURL = URL(fileURLWithPath: folder)
        panel.begin { [weak self] response in
            if response == .OK, let url = panel.url { self?.folder = url.path; self?.savePreferences() }
        }
    }
}

final class PeerTileState: ObservableObject { @Published var targeted = false; @Published var hovered = false }
struct PeerTile: View {
    let computer: PeerComputer
    private var peer: Peer { computer.endpoints[0] }
    @ObservedObject var model: ClientModel
    @StateObject private var tile = PeerTileState()
    private var highlighted: Bool { tile.targeted || tile.hovered }
    var body: some View {
        Button {
            model.selected = peer.id
            model.chooseFiles(for: computer)
        } label: {
            VStack(spacing: 6) {
                Image(systemName: peer.symbolName)
                    .font(.system(size: 24, weight: .light))
                    .foregroundStyle(model.theme.accent)
                    .frame(width: 48, height: 48)
                    .background(model.theme.base, in: Circle())
                    .accessibilityHidden(true)
                Text(peer.name).font(.system(size: 12, weight: .semibold))
                    .multilineTextAlignment(.center).lineLimit(2).frame(height: 32)
                Text(peer.platform).font(.system(size: 10)).foregroundStyle(model.theme.muted).lineLimit(1)
                Text(verbatim: computer.endpoints.count == 1 ? peer.endpointLabel : String(computer.endpoints.count) + " network addresses")
                    .font(.system(size: 9, design: .monospaced)).foregroundStyle(model.theme.muted)
                    .lineLimit(1).truncationMode(.middle)
            }
            .padding(12).frame(maxWidth: .infinity, maxHeight: .infinity)
            .aspectRatio(1, contentMode: .fit)
            .background(tile.targeted ? model.theme.accent.opacity(0.18) : model.theme.surface)
            .clipShape(RoundedRectangle(cornerRadius: 14))
            .overlay(RoundedRectangle(cornerRadius: 14).stroke(highlighted ? model.theme.accent : .clear, lineWidth: tile.targeted ? 2 : 1))
            .contentShape(RoundedRectangle(cornerRadius: 14))
        }
        .buttonStyle(.plain)
        .contextMenu { Button("Save address to Favorites"){model.favoriteComputer(computer)} }
        .onHover { tile.hovered = $0 }
        .onDrop(of: [UTType.fileURL.identifier], isTargeted: $tile.targeted) { model.drop($0, on: computer) }
        .help("Click or drop a file or directory to send to \(peer.name)\n\(peer.transferFeatures)")
        .accessibilityLabel("\(peer.name), \(peer.platform), \(computer.endpoints.count == 1 ? peer.endpointLabel : String(computer.endpoints.count) + " network addresses")")
        .accessibilityHint("Choose a file to send, or drop a file onto this computer. \(peer.receiverLimits)")
    }
}
struct MainView: View {
    @ObservedObject var model: ClientModel
    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 30, height: 30)
                Text("BitSkim").font(.system(size: 17, weight: .semibold, design: .rounded))
                Text("0.3").font(.system(size: 9, design: .monospaced)).foregroundStyle(model.theme.muted)
                Spacer()
                if model.keepInMenuBar {
                    Button { model.hideWindow?() } label: { Image(systemName: "menubar.arrow.up.rectangle") }
                        .help("Hide to menu bar").accessibilityLabel("Hide to menu bar")
                }
                Button { model.tools = true } label: { Image(systemName: "info.circle") }.help("Transfer tools, history and device pairing")
                Button { model.openPreferences?() } label: { Image(systemName: "slider.horizontal.3") }
                    .help("Preferences").accessibilityLabel("Preferences")
            }.buttonStyle(.plain).padding(.horizontal, 16).padding(.vertical, 12)
            Rectangle().fill(model.theme.muted.opacity(0.16)).frame(height: 1)
            HStack {
                Text("NEARBY").font(.system(size: 9, weight: .medium, design: .monospaced)).foregroundStyle(model.theme.muted)
                Spacer()
                Button { model.refresh() } label: { Image(systemName: "arrow.clockwise") }.help("Refresh computers").accessibilityLabel("Refresh")
                Button("Connect by IP") { model.manual = true }.font(.system(size: 11))
            }.buttonStyle(.plain).padding(.horizontal, 16).padding(.top, 13).padding(.bottom, 8)
            ScrollView {
                if !model.favorites.isEmpty {
                    VStack(alignment:.leading,spacing:8){
                        Text("FAVORITES").font(.caption).foregroundStyle(model.theme.muted)
                        ForEach(model.favorites){peer in HStack{
                            Button {model.chooseFile(for:peer)} label:{VStack(alignment:.leading){Text(peer.name);Text(peer.endpointLabel).font(.caption.monospaced()).foregroundStyle(model.theme.muted)}}.buttonStyle(.plain)
                            Spacer();Button {model.removeFavorite(peer)} label:{Image(systemName:"star.slash")}.help("Remove favorite").accessibilityLabel("Remove favorite \(peer.name)")
                        }}
                        Text("Saved addresses are checked when connecting. Saving does not trust a device.").font(.caption).foregroundStyle(model.theme.muted)
                    }.padding(16)
                }
                if model.peers.isEmpty {
                    VStack(spacing: 9) {
                        Image(systemName: "dot.radiowaves.left.and.right").font(.system(size: 25, weight: .ultraLight)).foregroundStyle(model.theme.accent)
                        Text("Waiting for your other computer").font(.system(size: 12, weight: .medium))
                        Text("Open BitSkim on the same LAN, or connect by IP.").font(.system(size: 10)).foregroundStyle(model.theme.muted)
                    }.frame(maxWidth: .infinity).padding(.vertical, 32)
                } else {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 160, maximum: 190), spacing: 12)], alignment: .leading, spacing: 12) {
                        ForEach(model.computers) { PeerTile(computer: $0, model: model) }
                    }
                    .padding(.horizontal, 16).padding(.top, 4).padding(.bottom, 16)
                }
            }.frame(minHeight: 130)
            VStack(alignment: .leading, spacing: 6) {
                HStack(spacing: 6) {
                    Circle().fill(model.startupError.isEmpty ? model.theme.accent : .orange).frame(width: 5, height: 5)
                    Text(model.status).font(.system(size: 10)).lineLimit(2)
                    Spacer(minLength: 0)
                    if model.active || model.scanning { Button("Cancel") { model.cancel() }.font(.system(size: 10)) }
                }
                if model.active {
                    Text((model.filePosition.isEmpty ? "" : model.filePosition + " · ") + model.filename).font(.system(size: 9)).foregroundStyle(model.theme.muted).lineLimit(1)
                    Text(model.transferAmounts).font(.system(size: 10, design: .monospaced))
                        .foregroundStyle(model.theme.muted).lineLimit(2)
                    HStack(spacing: 12) {
                        ProgressView(value: model.fraction).controlSize(.mini)
                        Text(model.transferSpeed).font(.system(size: 10, design: .monospaced))
                            .foregroundStyle(model.theme.accent).frame(minWidth: 76, alignment: .trailing)
                    }
                } else {
                    Text(model.receiving ? (model.visible ? "Visible as \(model.wireName)" : "Hidden · manual reception enabled") : "Incoming transfers off")
                        .font(.system(size: 9)).foregroundStyle(model.theme.muted).lineLimit(1)
                }
                Text(model.progressSummary).font(.system(size: 10)).foregroundStyle(model.theme.muted).lineLimit(2)
                Text(model.active ? (model.encrypted ? "LOCAL NETWORK · TLS ENCRYPTED" : (model.transportMode == 2 ? "LOCAL NETWORK · TLS CONNECTING" : "LOCAL NETWORK · UNENCRYPTED")) : (model.transportMode == 2 ? "LOCAL NETWORK · ENCRYPTION REQUIRED" : model.transportMode == 1 ? "LOCAL NETWORK · PREFER ENCRYPTION" : "LOCAL NETWORK · ENCRYPTION DISABLED")).font(.system(size: 8, design: .monospaced)).foregroundStyle(model.theme.muted)
            }.frame(maxWidth: .infinity, alignment: .leading).padding(13).background(model.theme.surface)
        }
        .foregroundStyle(model.theme.text).background(model.theme.base)
        .tint(model.theme.accent).accentColor(model.theme.accent).preferredColorScheme(model.theme.dark ? .dark : .light)
        .sheet(isPresented: $model.tools) { TransferToolsView(model: model) }
        .sheet(isPresented: $model.manual) {
            VStack(alignment: .leading, spacing: 14) {
                Text("Connect by IP").font(.system(size: 16, weight: .semibold))
                Text("BitSkim must be running on the other computer.").font(.system(size: 11)).foregroundStyle(model.theme.muted)
                TextField("IPv4 address", text: $model.manualIP)
                HStack { Text("Port").font(.system(size: 11)); TextField("Port", text: $model.manualPort).frame(width: 80) }
                Button("Save address to Favorites"){model.saveManualFavorite()}
                HStack { Spacer(); Button("Cancel") { model.manual = false }; Button("Choose File…") { model.manual = false; model.sendManual() }.keyboardShortcut(.defaultAction) }
            }.padding(20).frame(width: 320).foregroundStyle(model.theme.text).background(model.theme.base)
                .preferredColorScheme(model.theme.dark ? .dark : .light).tint(model.theme.accent)
        }
    }
}
struct PreferencesView: View {
    @ObservedObject var model: ClientModel
    var close: () -> Void
    var body: some View {
        VStack(spacing: 0) {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Text("Preferences").font(.system(size: 20, weight: .semibold, design: .rounded))
                GroupBox {
                    VStack(alignment: .leading, spacing: 11) {
                        Picker("Theme", selection: $model.themeID) {
                            ForEach(AppTheme.all) { Text($0.name).tag($0.id) }
                        }.onChange(of: model.themeID) { _ in model.savePreferences() }
                        HStack(spacing: 5) {
                            ForEach(AppTheme.all) { theme in
                                Button { model.applyTheme(theme.id) } label: {
                                    Circle().fill(theme.accent).frame(width: 18, height: 18).padding(3)
                                        .background(Circle().fill(theme.base))
                                        .overlay(Circle().stroke(model.themeID == theme.id ? model.theme.text : .clear, lineWidth: 1))
                                }.buttonStyle(.plain).help(theme.name).accessibilityLabel(theme.name)
                            }
                        }
                    }.padding(6)
                } label: { Text("Appearance").font(.system(size: 11, weight: .semibold)) }
                GroupBox {
                    VStack(alignment: .leading, spacing: 9) {
                        Toggle("Keep running in the menu bar", isOn: $model.keepInMenuBar)
                            .onChange(of: model.keepInMenuBar) { value in if !value { model.startInMenuBar = false }; model.savePreferences() }
                        Toggle("Start minimized to the menu bar", isOn: $model.startInMenuBar)
                            .onChange(of: model.startInMenuBar) { _ in model.savePreferences() }
                        Text("Closing the window keeps discovery and reception active when menu-bar mode is enabled. This does not add a login item.")
                            .font(.system(size: 10)).foregroundStyle(model.theme.muted)
                    }.padding(6)
                } label: { Text("Menu bar & startup").font(.system(size: 11, weight: .semibold)) }
                GroupBox {
                    VStack(alignment: .leading, spacing: 9) {
                        TextField("Client name", text: $model.name)
                        Toggle("Visible to other computers", isOn: $model.visible)
                        Toggle("Allow incoming transfers", isOn: $model.receiving)
                        Toggle("Automatically accept file offers", isOn: $model.autoAccept)
                        Toggle("Auto-accept only verified devices", isOn: $model.trustedAutoAcceptOnly)
                        Toggle("Play completion sound", isOn: $model.completionSound)
                        Toggle("Always ask where to save", isOn: $model.askLocation)
                        HStack { Text(model.folder).font(.system(size: 10)).lineLimit(2); Spacer(); Button("Folder…") { model.chooseFolder() } }
                        Text("Unknown devices ask for approval when verified-only is on. Auto-accept still asks for a location when “Always ask” is on.")
                            .font(.system(size: 10)).foregroundStyle(model.theme.muted)
                    }.padding(6)
                } label: { Text("This computer & incoming files").font(.system(size: 11, weight: .semibold)) }
                GroupBox {
                    VStack(alignment: .leading, spacing: 9) {
                        HStack { Text("Send limit (KiB/s)"); Spacer(); TextField("0", text: $model.sendLimitKiB).frame(width: 100) }
                        HStack { Text("Receive limit (KiB/s)"); Spacer(); TextField("0", text: $model.receiveLimitKiB).frame(width: 100) }
                        Text("0 = Unlimited. Limits apply to file contents, starting with the next file. Receiving with a cap requires an updated sender.").font(.system(size: 10)).foregroundStyle(model.theme.muted)
                    }.padding(6)
                } label: { Text("Network").font(.system(size: 11, weight: .semibold)) }
                GroupBox {
                    VStack(alignment: .leading, spacing: 9) {
                        Picker("Encryption", selection: $model.securityMode) {
                            Text("Disable encryption").tag(0)
                            Text("Prefer encryption").tag(1)
                            Text("Force encryption").tag(2)
                        }
                        SecureField("Optional 64-character pairing key", text: $model.pairingKey)
                        HStack {
                            Button("Generate key") { model.generateKey() }
                            Button("Copy key") { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(model.pairingKey, forType: .string) }
                        }
                        Text("Prefer encrypts automatically when both clients allow it; otherwise it uses plaintext. Force rejects plaintext. Without a pairing key, encryption does not authenticate the peer. An optional matching key authenticates paired computers. Discovery remains public.")
                            .font(.system(size: 10)).foregroundStyle(model.theme.muted)
                        Toggle("Retain interrupted downloads for resume", isOn: $model.resumable)
                        Button("Review retained partial files…") { model.reviewRetainedFiles() }
                        Text("Resume works with capable clients. Explicit cancellation removes the current checkpoint. Updated peers can accept a displayed batch once; older peers ask per file. Trusted encrypted peers can explicitly resume existing folders; matching files and partial data are verified before continuing.").font(.system(size: 10)).foregroundStyle(model.theme.muted)
                    }.padding(6).disabled(model.active || model.queued > 0)
                } label: { Text("Transfers & encryption").font(.system(size: 11, weight: .semibold)) }
                GroupBox {
                    VStack(alignment: .leading, spacing: 9) {
                        Link("github.com/retrocs-org/bitskim", destination: URL(string: "https://github.com/retrocs-org/bitskim")!)
                            .accessibilityLabel("BitSkim source repository on GitHub")
                        Link("bitskim.retrocs.org", destination: URL(string: "https://bitskim.retrocs.org")!)
                            .accessibilityLabel("BitSkim website")
                        Text("Build " + String(cString:bs_build_id())).textSelection(.enabled)
                        Text("Direct local transfers. No account required.")
                            .font(.system(size: 10)).foregroundStyle(model.theme.muted)
                    }.padding(6).frame(maxWidth: .infinity, alignment: .leading)
                } label: { Text("About BitSkim 0.3").font(.system(size: 11, weight: .semibold)) }
            }.padding(18).font(.system(size: 11))
        }
        Divider()
        HStack {
            Text("BitSkim 0.3").font(.system(size: 9)).foregroundStyle(model.theme.muted)
            Spacer()
            Button("Save Preferences") { model.savePreferences() }.keyboardShortcut("s", modifiers: .command)
            Button("Close") { model.savePreferences(); close() }
                .keyboardShortcut("w", modifiers: .command)
        }.padding(12).font(.system(size: 11))
        }.onExitCommand { model.savePreferences(); close() }
        .sheet(isPresented:$model.retainedOpen,onDismiss:{model.closeRetainedFiles()}) {
            RetainedFilesView(model:model)
        }
        .foregroundStyle(model.theme.text).background(model.theme.base).tint(model.theme.accent)
            .preferredColorScheme(model.theme.dark ? .dark : .light)
    }
}

struct TransferToolsView: View {
    @ObservedObject var model: ClientModel
    @State private var supportOpen = false
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack { Text("Transfer tools").font(.title2); Spacer(); Button("Close") { model.tools = false }.keyboardShortcut(.cancelAction) }
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    DisclosureGroup("Transfer recovery") {
                        Text(model.recoveryReport()).font(.system(.caption,design:.monospaced)).textSelection(.enabled)
                        if let engine = model.engine {
                            if bs_error_actions(engine) & UInt32(BS_ERROR_RETRY) != 0 { Button("Retry outgoing file") { if bs_error_retry(engine)==0 {model.error(String(cString:bs_user_error(engine)))} } }
                            if model.queuePaused && model.queued>0 { Button("Continue reviewed queue") { bs_queue_continue(engine) } }
                        }
                    }
                    Button("Preview a support report…") { supportOpen = true }
                    Picker("Existing files", selection: $model.conflictPolicy) {
                        Text("Rename safely").tag(0); Text("Skip").tag(1); Text("Replace").tag(2)
                    }.onChange(of: model.conflictPolicy) { value in if let engine = model.engine { bs_conflict_policy(engine, Int32(value)) } }
                    Text("Applies to remaining files in an approved collection. Rename is the default. Replace is an explicit choice for this session.").font(.caption)
                    Divider()
                    Text("Device pairing").font(.headline)
                    if !model.verificationCode.isEmpty {
                        Text("This connection: " + model.verificationCode).font(.system(.title3, design: .monospaced)).textSelection(.enabled)
                        Text(model.trustedDevice ? "Saved device identity matches." : "Compare the entire code with the other computer over a trusted channel. Enter the code shown there, then trust on both computers.")
                        TextField("Code from the other screen (XXXX-XXXX-XXXX)", text: $model.otherPairingCode)
                        Button("Trust device") { model.trustDevice() }
                    } else { Text("Pair during an encrypted connection. Shared-key connections use the existing key instead. Retro clients without TLS cannot pair.") }
                    Button("Forget current or last device") { model.forgetDevice() }
                    Button("Invite a phone with QR") { model.invitationAddress=model.invitationAddresses.first ?? "";model.invitationText="";model.invitationImage=nil;model.invitationOpen=true }
                    Toggle("Preserve file dates, retro metadata and .info files",isOn:$model.retroMetadata).disabled(model.active || model.queued>0).onChange(of:model.retroMetadata){_ in model.savePreferences()}
                    Text("Optional Amiga attributes/comments and RISC OS filetypes. Other systems retain a bound .bskmeta companion for onward transfer.").font(.caption)
                    Divider(); Text("Network status").font(.headline)
                    Picker("Local address for this test",selection:$model.testInterface) {
                        Text("Automatic route").tag("")
                        ForEach(model.invitationAddresses,id:\.self) { Text($0).tag($0) }
                    }
                    HStack { TextField("IPv4 address or IPv4:port", text: $model.testAddress); Button("Test connection") { model.testConnection() } }
                    Text(model.connectionGuide()).font(.caption).textSelection(.enabled)
                    Text(model.diagnostics()).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                    if !model.peers.isEmpty {
                        Divider(); Text("Nearby computer compatibility").font(.headline)
                        ForEach(model.peers) { peer in
                            VStack(alignment: .leading, spacing: 4) {
                                Text(peer.name).font(.subheadline.bold())
                                Text(peer.receiverLimits).font(.caption).textSelection(.enabled)
                            }
                        }
                    }
                    Divider(); Text("Saved recent transfers").font(.headline)
                    Button("Clear saved history…"){model.clearHistory()}.disabled(model.historyCount==0)
                    if model.historyCount == 0 { Text("No transfers yet.") }
                    ForEach(0..<model.historyCount, id: \.self) { index in
                        let serial=model.historySerial(index)
                        VStack(alignment: .leading) {
                            Text(model.historyText(index)).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
                            HStack { Button("Retry outgoing") { model.retryHistory(serial) }; Button("Show in Finder") { model.revealHistory(serial) } }
                        }.padding(10).background(model.theme.surface).cornerRadius(8)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
        }.padding(20).frame(width: 600, height: 600).foregroundStyle(model.theme.text).background(model.theme.base)
        .sheet(isPresented:$supportOpen){SupportReportView(model:model,open:$supportOpen)}
        .sheet(isPresented:$model.invitationOpen){VStack(spacing:14){Text("Connect a phone").font(.title2);Picker("LAN address",selection:$model.invitationAddress){ForEach(model.invitationAddresses,id:\.self){Text($0).tag($0)}};Button("Generate invitation"){model.makeInvitation()};TimelineView(.periodic(from:.now,by:1)){context in if context.date<model.invitationExpires,let image=model.invitationImage {Image(nsImage:image).interpolation(.none).resizable().frame(width:300,height:300).padding(16).background(Color.white);Text("Expires in \(Int(model.invitationExpires.timeIntervalSince(context.date))) seconds")}else if !model.invitationText.isEmpty {Text("Invitation expired. Generate a new code.")}};Text("Scan in BitSkim. The code checks this device’s identity; you still approve incoming files.").font(.caption);Button("Close"){model.invitationOpen=false;model.invitationImage=nil;model.invitationText=""}}.padding(24).frame(width:400)}
    }
}

struct RetainedFilesView: View {
    @ObservedObject var model: ClientModel
    var body: some View {
            VStack(alignment:.leading,spacing:14) {
                Text("Retained partial files").font(.title2)
                Text(model.retainedFolder).font(.caption).textSelection(.enabled)
                Text(model.retainedReport).fixedSize(horizontal:false,vertical:true)
                ScrollView { VStack(alignment:.leading,spacing:10) { ForEach(model.retainedItems,id:\.self) { Text($0).font(.system(.body,design:.monospaced)).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading) } } }.frame(minHeight:200)
                HStack { Button("Close",action:model.closeRetainedFiles).keyboardShortcut(.cancelAction);Spacer();Button("Remove reviewed partials…",action:model.removeRetainedFiles).disabled(model.retainedPhase != 2 || model.retainedCount == 0 || model.active || model.queued > 0) }
            }.padding(20).frame(width:620,height:500).foregroundStyle(model.theme.text).background(model.theme.base)
    }
}

struct SupportReportView: View {
    @ObservedObject var model: ClientModel
    @Binding var open: Bool
    @State private var names = false
    @State private var addresses = false
    @State private var paths = false
    @State private var preview = ""
    private var flags: UInt32 { (names ? 1 : 0) | (addresses ? 2 : 0) | (paths ? 4 : 0) }
    private func refresh() { preview = model.supportReport(flags) }
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack { Text("Share a support report").font(.title2); Spacer(); Button("Close") { open = false }.keyboardShortcut(.cancelAction) }
            Text("Preview exactly what you will share. Device names, addresses and file paths are redacted unless you include them. Credentials, pairing codes and device IDs are always excluded. Nothing is uploaded automatically.")
            Toggle("Include hostnames", isOn: $names)
            Toggle("Include network addresses", isOn: $addresses)
            Toggle("Include paths and filenames", isOn: $paths)
            ScrollView { Text(preview.isEmpty ? "Report unavailable." : preview).font(.system(.caption, design: .monospaced)).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading) }
                .padding(12).background(model.theme.surface).cornerRadius(8)
            HStack {
                Button("Refresh preview") { refresh() }
                Spacer()
                Button("Copy preview") { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(preview, forType: .string) }.disabled(preview.isEmpty)
                Button("Save preview…") {
                    let report = preview
                    let panel = NSSavePanel(); panel.nameFieldStringValue = "BitSkim-support.txt"
                    panel.begin { response in
                        guard response == .OK, let url = panel.url else { return }
                        do { try report.write(to: url, atomically: true, encoding: .utf8) }
                        catch { model.error("Could not save the support report: \(error.localizedDescription)") }
                    }
                }.disabled(preview.isEmpty)
            }
        }.padding(24).frame(width:600,height:640).foregroundStyle(model.theme.text).background(model.theme.base)
            .onAppear { refresh() }.onChange(of:flags) { _ in refresh() }
    }
}

final class DestinationPreviewState:ObservableObject {
    let engine:OpaquePointer,serial:UInt,total:Int
    @Published var checked=0;@Published var summary="Checking destination…";@Published var ready=false
    init(engine:OpaquePointer,serial:UInt,total:Int){self.engine=engine;self.serial=serial;self.total=total}
    func refresh(){var p=BSPreflightProgress();guard bs_transfer_serial(engine)==serial,bs_preflight_progress(engine,&p) != 0 else{return};if checked != Int(p.checked){checked=Int(p.checked)};let good=p.complete != 0 && p.blocked==0;if ready != good{ready=good};var bytes=[CChar](repeating:0,count:1024);_ = bs_preflight_summary(engine,&bytes,bytes.count);let report=String(cString:bytes);if summary != report{summary=report}}
    func row(_ index:Int)->String {var item=BSPreflightItem();guard bs_transfer_serial(engine)==serial,bs_preflight_item(engine,Int32(index),&item) != 0 else{return "Checking entry \(index+1)…"};let flags=item.flags;let notes=[(BS_PREFLIGHT_RENAMED,"renamed"),(BS_PREFLIGHT_EXISTS,"existing"),(BS_PREFLIGHT_COLLISION,"possible name/case collision"),(BS_PREFLIGHT_SKIP,"skip"),(BS_PREFLIGHT_BLOCKED,"blocked")].compactMap{flags & UInt32($0.0) != 0 ? $0.1:nil};return text(item.source)+" → "+text(item.destination)+(notes.isEmpty ? "":" · "+notes.joined(separator:", "))}
}
struct DestinationPreviewRows:View {
    @ObservedObject var state:DestinationPreviewState;let theme:AppTheme
    var body:some View{VStack(alignment:.leading){Text(state.summary).font(.caption);ScrollView{LazyVStack(alignment:.leading,spacing:10){ForEach(0..<state.total,id:\.self){index in Text(state.row(index)).font(.caption.monospaced()).textSelection(.enabled).frame(maxWidth:.infinity,alignment:.leading)}}}}.padding(12).foregroundStyle(theme.text).background(theme.base).preferredColorScheme(theme.dark ? .dark:.light)}
}
