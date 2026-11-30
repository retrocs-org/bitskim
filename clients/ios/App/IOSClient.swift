import SwiftUI
import UIKit
import Network
import Darwin

func wireText<T>(_ value: T) -> String {
    var value = value
    return withUnsafeBytes(of: &value) { bytes in
        String(decoding: bytes.prefix { $0 != 0 }, as: UTF8.self)
    }
}
struct MobileOffer: Identifiable {
    let id: UInt, name: String, peer: String, size: UInt, count: Int
}
struct MobileHistory: Identifiable, Equatable {
    let id: UInt, name: String, message: String, integrity: String
}

@MainActor final class IOSClient: ObservableObject {
    @Published var peers: [MobilePeer] = []
    @Published var favorites: [MobilePeer] = []
    @Published var preflightReport=""
    @Published var preflightReady=false
    @Published var addresses: [String] = []
    @Published var status = "Open BitSkim to receive files."
    @Published var active = false
    @Published var transferred: UInt = 0
    @Published var total: UInt = 0
    @Published var offer: MobileOffer?
    @Published var code = ""
    @Published var trusted = false
    @Published var otherCode = ""
    @Published var diagnostics = ""
    @Published var retainedReport = ""
    @Published var retainedItems: [String] = []
    @Published var retainedPhase = 0
    @Published var retainedCount = 0
    private var retainedListKey = ""

    @Published var history: [MobileHistory] = []
    @Published var error: String?
    @Published var recoveryActions: UInt32 = 0
    @Published var importing = false
    @Published var filePicker = false
    @Published var folderPicker = false
    private var cleanupRunning = false
    private var lastCleanup = Date.distantPast
    private var preparationToken: UUID?
    private var manifestWork: Task<SendReview, Error>?
    @Published var sharedFiles: [URL] = []
    @Published var review: SendReview?
    @Published var progress = MobileProgress()
    private var reviewLease = false
    private var reviewCopies: [URL] = []
    private var planPrefix: [UInt64] = [0]
    private var sendPlan: [SendEntry] = [] { didSet { planPrefix = [0]; for entry in sendPlan { planPrefix.append(planPrefix.last! + entry.bytes) } } }
    @Published var retroMetadata = UserDefaults.standard.bool(forKey:"retroMetadata")
    private var invitationText: String?
    @Published var security = UserDefaults.standard.object(forKey: "security") as? Int ?? 1
    private var fileBrowserRequests = 0
    private var importBrowserOpen = false
    private var browseBeforeRecipient = false
    private var generation: UInt = 0
    private var engine: OpaquePointer?
    private var timer: Timer?
    private var displayedOffer: UInt = 0
    private var lastDisplay = Date.distantPast
    private var lastAddressUpdate = Date.distantPast
    private var sending: [URL] = []
    private var destination: (peer: String?, address: String, port: UInt16, name: String)?
    private var platformReady = false
    let received: URL
    let listeningPort: UInt16
    let discovery = (Bundle.main.object(forInfoDictionaryKey: "BitSkimBroadcastDiscovery") as? String) == "YES"
    private let support: URL
    private let imports: URL
    private let inboxOverride: URL?
    private let identityStore: URL
    private let defaults = UserDefaults.standard

    init(listeningPort: UInt16? = nil, storage: URL? = nil, inbox: URL? = nil, identity: URL? = nil) {
        inboxOverride = inbox
        self.listeningPort = listeningPort ?? {
            guard let value = Bundle.main.object(forInfoDictionaryKey: "BitSkimListeningPort") as? String, let port = UInt16(value), port > 0 else { return UInt16(BS_PORT) }
            return port
        }()
        let fm = FileManager.default
        received = (storage ?? fm.urls(for: .documentDirectory, in: .userDomainMask)[0]).appendingPathComponent("Received", isDirectory: true)
        support = storage ?? fm.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        identityStore = identity ?? support.appendingPathComponent("Trust", isDirectory: true)
        imports = support.appendingPathComponent("Outgoing", isDirectory: true)
    }
    private func sharedInbox() throws -> URL {
        if let inboxOverride { try FileManager.default.createDirectory(at: inboxOverride, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700]); return inboxOverride }
        return try ShareInbox.root()
    }
    func start() {
        guard engine == nil else { return }
        do {
            let fm = FileManager.default, trust = identityStore
            for folder in [received, support, imports, trust] {
                try fm.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700, .protectionKey: FileProtectionType.completeUntilFirstUserAuthentication])
            }
            var privateURL = trust, values = URLResourceValues(); values.isExcludedFromBackup = true
            try privateURL.setResourceValues(values)
            let id = defaults.string(forKey: "installationID") ?? UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
            defaults.set(id, forKey: "installationID")
            platformReady = bs_platform_init() != 0
            var config = BSConfig()
            func store<T>(_ string: String, in field: inout T) {
                withUnsafeMutableBytes(of: &field) { buffer in
                    let bytes = Array(string.utf8); precondition(bytes.count < buffer.count)
                    for index in buffer.indices { buffer[index] = 0 }
                    for (index, byte) in bytes.enumerated() { buffer[index] = byte }
                }
            }
            store(UIDevice.current.model, in: &config.name); store("iOS", in: &config.platform); store(id, in: &config.id)
            config.port = listeningPort; config.discovery_port = UInt16(BS_PORT); config.visible = discovery ? 1 : 0; config.receiving = fileBrowserRequests == 0 ? 1 : 0
            guard platformReady, let client = bs_create(&config, nil, nil) else {
                throw messageError("Cannot start the local listener. Check Local Network permission and whether another BitSkim copy is open.")
            }
            engine = client
            if bs_favorites_configure(client,support.appendingPathComponent("favorites.dat").path)==0 {self.error=String(cString:bs_user_error(client))}
            guard bs_trust_configure(client, trust.path) != 0, bs_security_configure(client, Int32(security), "") != 0 else {
                throw messageError("Cannot initialize saved device identities and encryption.")
            }
            let saved = support.appendingPathComponent("transfers.dat")
            if bs_state_configure(client,saved.path)==0 { self.error=String(cString:bs_state_error(client)) }
            sending=(0..<Int(bs_queue_count(client))).compactMap { index in
                var item=BSQueueItem();guard bs_queue_item(client,Int32(index),&item) != 0 else{return nil};return URL(fileURLWithPath:wireText(item.path))
            }
            var restoredBatches = Set<URL>()
            for file in sending { for root in [imports, try? sharedInbox()].compactMap({ $0 }) {
                if let batch = ShareInbox.ownedBatch(file, inbox: root), restoredBatches.insert(batch).inserted { try ShareInbox.markQueued(file, inbox: root) }
            } }
            bs_metadata_enable(client,retroMetadata ? 1:0)
            bs_conflict_policy(client, BS_CONFLICT_RENAME)
            bs_batch_enable(client, 1)
            bs_resume_enable(client, 1)
            timer = Timer.scheduledTimer(withTimeInterval: 0.02, repeats: true) { [weak self] _ in
                MainActor.assumeIsolated { self?.tick() }
            }
            refreshSharedFiles()
            tick()
        } catch {
            self.error = error.localizedDescription
            stop()
        }
    }
    func stop() {
        closeReview(); preparationToken = nil; importing = false; importBrowserOpen = false; fileBrowserRequests = 0
        generation &+= 1
        timer?.invalidate(); timer = nil
        if let client = engine { _ = bs_state_flush(client); updateHistory(client); bs_destroy(client) }
        engine = nil
        if platformReady { bs_platform_cleanup(); platformReady = false }
        sending = []; offer = nil; filePicker = false; displayedOffer = 0; active = false; peers = []; code = ""; trusted = false
        status = "Receiving paused while BitSkim is in the background. Open the app to reconnect."
    }
    private func tick() {
        guard let client = engine else { return }
        bs_service(client, 4)
        var state = bs_status(client)!.pointee
        var recovery = BSRecoveryProgress(); if bs_recovery_progress(client,&recovery) != 0 && recovery.phase == 2 { state.transferred = recovery.checked_bytes; state.total = recovery.check_total };let serial = bs_transfer_serial(client)
        if offer != nil && (state.awaiting_decision == 0 || serial != displayedOffer) { offer = nil }
        if state.awaiting_decision != 0 && serial != displayedOffer {
            displayedOffer = serial; filePicker = false
            let next = MobileOffer(id: serial, name: wireText(state.filename), peer: wireText(state.peer_name), size: state.total, count: Int(bs_batch_count(client)))
            // Let a document picker finish dismissing before presenting approval.
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { [weak self] in
                guard let self, self.matches(serial) else { return }; self.offer = next
            }
        }
        guard Date().timeIntervalSince(lastDisplay) >= 0.2 else { return }
        lastDisplay = Date()
        refreshRetainedFiles()
        if Date().timeIntervalSince(lastAddressUpdate) >= 5 {
            let nextAddresses = Self.lanAddresses(); if addresses != nextAddresses { addresses = nextAddresses }
            lastAddressUpdate = Date()
        }
        if active != (state.active != 0) { active = state.active != 0 }
        let nextActions = bs_error_actions(client); if recoveryActions != nextActions { recoveryActions = nextActions }
        let message = String(cString:bs_user_status(client)); if status != message { status = message }
        if transferred != state.transferred { transferred = state.transferred }; if total != state.total { total = state.total }
        let next = (0..<Int(bs_peer_count(client))).compactMap { i -> MobilePeer? in
            guard let p = bs_peer(client, Int32(i))?.pointee else { return nil }
            return MobilePeer(deviceID: wireText(p.id), name: wireText(p.name), platform: wireText(p.platform), address: wireText(p.address), port: p.port)
        }
        if peers != next { peers = next }
        let saved=(0..<Int(bs_favorite_count(client))).compactMap{index -> MobilePeer? in var p=BSPeer();guard bs_favorite_item(client,Int32(index),&p) != 0 else{return nil};return MobilePeer(deviceID:wireText(p.id),name:wireText(p.name),platform:wireText(p.platform),address:wireText(p.address),port:p.port)}
        if favorites != saved {favorites=saved}
        var preview=BSPreflightProgress();let present=bs_preflight_progress(client,&preview) != 0
        let ready=present && preview.complete != 0 && preview.blocked==0;if preflightReady != ready{preflightReady=ready}
        var preflight=[CChar](repeating:0,count:1024);if present{_ = bs_preflight_summary(client,&preflight,preflight.count)};let previewText=String(cString:preflight);if preflightReport != previewText{preflightReport=previewText}
        var buffer = [CChar](repeating: 0, count: 8192)
        _ = bs_diagnostics(client, &buffer, buffer.count); let report = String(cString: buffer)
        if diagnostics != report { diagnostics = report }
        var pairing = [CChar](repeating: 0, count: 20)
        let nextCode = bs_pairing_code(client, &pairing) != 0 ? String(cString: pairing) : ""
        if code != nextCode { code = nextCode }
        let nextTrust = bs_trust_status(client) == 1; if trusted != nextTrust { trusted = nextTrust }
        updateProgress(client, state: state)
        updateHistory(client)
        if !active && bs_queue_count(client) == 0 && bs_queue_scanning(client) == 0 { cleanupSending() }
    }
    private func updateProgress(_ client: OpaquePointer, state: BSStatus) {
        var next = MobileProgress()
        next.filename = wireText(state.filename)
        next.queued = Int(bs_queue_count(client)); next.paused = bs_queue_paused(client) != 0
        next.rate = state.active != 0 ? UInt64(bs_transfer_rate(client)) : 0
        var report = [CChar](repeating: 0, count: 256)
        _ = bs_progress_summary(client, &report, report.count)
        next.summary = String(cString: report)
        var position: UInt = 0, count: UInt = 0
        bs_queue_progress(client, &position, &count)
        if state.incoming == 0, !sendPlan.isEmpty, Int(count) == sendPlan.count, position > 0 {
            let completed = min(Int(position - 1), sendPlan.count)
            next.position = "File \(position) of \(count)"
            next.overallTotal = planPrefix.last ?? 0
            next.overallDone = min(next.overallTotal, planPrefix[completed] + UInt64(state.transferred))
            next.remainingSeconds = state.active != 0 ? MobileProgress.eta(remaining: next.overallTotal - next.overallDone, rate: next.rate) : nil
        } else {
            let count = bs_batch_count(client)
            if count > 0 { next.position = "Item \(bs_batch_index(client) + 1) of \(count)" }
            next.remainingSeconds = state.active != 0 && state.awaiting_decision == 0 ? MobileProgress.eta(remaining: UInt64(state.total - min(state.total, state.transferred)), rate: next.rate) : nil
        }
        if progress != next { progress = next }
    }
    private func updateHistory(_ client: OpaquePointer) {
        let next: [MobileHistory] = (0..<Int(bs_history_count(client))).compactMap { i in
            var item = BSHistoryItem(); guard bs_history_item(client, Int32(i), &item) != 0 else { return nil }
            let integrity = item.result != BS_RESULT_COMPLETE.rawValue ? "Incomplete — not verified" : (item.verified != 0 ? "Written file verified (CRC32)" : "Receiver verification not confirmed")
            return MobileHistory(id: item.serial, name: wireText(item.filename), message: wireText(item.message), integrity: integrity)
        }
        if history != next { history = next }
    }
    private func matches(_ serial: UInt) -> Bool {
        guard let client = engine else { return false }
        return bs_transfer_serial(client) == serial && bs_status(client)!.pointee.awaiting_decision != 0
    }
    func manifestName(_ index: Int, serial: UInt) -> String {
        guard matches(serial), let client = engine, let item = bs_batch_item(client, Int32(index))?.pointee else { return "Offer expired" }
        return wireText(item.filename)
    }
    func canResumeFolder(_ incoming: MobileOffer) -> Bool { matches(incoming.id) && engine.map { bs_batch_can_resume($0) != 0 } == true }
    func scanRetainedFiles() {
        guard let engine else{return};if bs_retained_scan(engine,received.path)==0 { error=String(cString:bs_user_error(engine));return };retainedListKey="";retainedItems=[];refreshRetainedFiles()
    }
    private func refreshRetainedFiles() {
        guard let engine else{return};var report=[CChar](repeating:0,count:1024);_ = bs_retained_summary(engine,&report,report.count);let value=String(cString:report);if retainedReport != value { retainedReport=value }
        let phase=Int(bs_retained_phase(engine)),count=Int(bs_retained_count(engine));if retainedPhase != phase { retainedPhase=phase };if retainedCount != count { retainedCount=count }
        let key="\(bs_retained_serial(engine)):\(phase):\(count)"
        if key != retainedListKey && phase != 1 && phase != 3 { retainedListKey=key;retainedItems=(0..<count).compactMap { index in var item=BSRetainedItem();guard bs_retained_item(engine,Int32(index),&item) != 0 else{return nil};return wireText(item.path)+" · \(item.bytes) bytes"+(item.removed==1 ? " · Removed" : item.removed == -2 ? " · Not fully removed" : item.removed<0 ? " · Kept (changed or locked)" : "") } }
    }
    var retainedSerial: UInt { engine.map {bs_retained_serial($0)} ?? 0 }
    func removeRetainedFiles(_ reviewed: UInt) { guard let engine else{return};if bs_retained_remove(engine,reviewed)==0 {error=String(cString:bs_user_error(engine))};refreshRetainedFiles() }
    func closeRetainedFiles() { if let engine {bs_retained_close(engine)};retainedPhase=0;retainedItems=[];retainedReport="" }
    func beginPreflight(_ incoming:MobileOffer,resume:Bool){guard incoming.count>0,matches(incoming.id),let engine else{return};preflightReady=false;if bs_preflight_begin(engine,received.path,resume ? 1:0)==0 {error=String(cString:bs_user_error(engine))}}
    func previewEntry(_ index:Int,serial:UInt)->String{guard matches(serial),let engine else{return "Offer expired"};var item=BSPreflightItem();guard bs_preflight_item(engine,Int32(index),&item) != 0 else{return manifestName(index,serial:serial)+" · Checking…"};let flags=item.flags;let notes=[(BS_PREFLIGHT_RENAMED,"renamed"),(BS_PREFLIGHT_EXISTS,"existing"),(BS_PREFLIGHT_COLLISION,"possible name/case collision"),(BS_PREFLIGHT_SKIP,"skip"),(BS_PREFLIGHT_BLOCKED,"blocked")].compactMap{flags & UInt32($0.0) != 0 ? $0.1:nil};return wireText(item.source)+" → "+wireText(item.destination)+(notes.isEmpty ? "":" · "+notes.joined(separator:", "))}
    func saveFavorite(_ peer:MobilePeer){guard let engine else{return};var saved=BSPeer()
        func store<T>(_ value:String,_ field:inout T){withUnsafeMutableBytes(of:&field){buffer in for i in buffer.indices{buffer[i]=0};for (i,byte) in value.utf8.prefix(buffer.count-1).enumerated(){buffer[i]=byte}}}
        store(peer.deviceID,&saved.id);store(peer.name,&saved.name);store(peer.platform,&saved.platform);store(peer.address,&saved.address);saved.port=peer.port
        if bs_favorite_put(engine,&saved)==0 {error=String(cString:bs_user_error(engine))}
    }
    func saveFavorite(address:String){guard let target=ConnectionTarget(address) else{error="Enter an IPv4 address and valid port.";return};saveFavorite(MobilePeer(deviceID:"",name:target.address,platform:"Manual connection",address:target.address,port:target.port))}
    func removeFavorite(_ peer:MobilePeer){guard let engine else{return};for index in 0..<Int(bs_favorite_count(engine)){var p=BSPeer();if bs_favorite_item(engine,Int32(index),&p) != 0 && wireText(p.address)==peer.address && p.port==peer.port && wireText(p.id)==peer.deviceID {if bs_favorite_remove(engine,Int32(index))==0 {error=String(cString:bs_user_error(engine))};return}}}
    func accept(_ incoming: MobileOffer, resumeExisting: Bool = false) {
        guard matches(incoming.id), let client = engine else { return }
        let success: Int32
        if incoming.count > 0 { success = resumeExisting ? bs_accept_batch_resume(client, received.path) : bs_accept_batch(client, received.path) }
        else {
            var path = [CChar](repeating: 0, count: Int(BS_PATH_MAX) + 1)
            guard bs_suggest_destination(received.path, incoming.name, 0, &path, path.count) != 0 else { error = "Cannot choose a safe destination."; return }
            success = bs_accept(client, String(cString: path))
        }
        if success == 0 { error = String(cString: bs_user_error(client)); return }
        offer = nil
    }
    func decline(_ incoming: MobileOffer) {
        if matches(incoming.id), let client = engine { bs_decline(client) }; offer = nil
    }
    func trust() {
        guard let client = engine, !code.isEmpty else { return }
        if bs_trust_current(client, otherCode.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()) == 0 { error = String(cString: bs_user_error(client)) }
        else { trusted = true; otherCode = ""; error = nil }
    }
    func cancel() { if let client = engine { bs_cancel(client) }; offer = nil; tick() }
    func supportReport(_ flags: UInt32) -> String {
        guard let engine else{return ""};var bytes=[CChar](repeating:0,count:16384)
        return bs_support_report(engine,flags,&bytes,bytes.count) != 0 ? String(cString:bytes) : ""
    }
    func recoveryReport() -> String {
        guard let engine else{return ""};var bytes=[CChar](repeating:0,count:2048)
        _ = bs_transfer_center(engine,&bytes,bytes.count);return String(cString:bytes)
    }
    func connectionGuide() -> String {
        guard let engine else{return ""};var bytes=[CChar](repeating:0,count:2048)
        _ = bs_connection_guide(engine,&bytes,bytes.count);return String(cString:bytes)
    }
    func testConnection(_ address: String, from local: String) {
        guard let engine else{return}
        if bs_network_test_from(engine,address,0,local)==0 {error=String(cString:bs_user_error(engine))};tick()
    }
    func retryFailure() { guard let client=engine else{return};if bs_error_retry(client)==0 { error=String(cString:bs_user_error(client)) };tick() }
    func testFailureConnection() { guard let client=engine else{return};let address=wireText(bs_status(client)!.pointee.peer_address);if bs_network_test(client,address,0)==0 { error=String(cString:bs_user_error(client)) };tick() }
    func retry() { if let client = engine { bs_queue_continue(client) } }
    func refresh() { if let client = engine { bs_refresh(client) }; refreshSharedFiles() }
    func setSecurity(_ value: Int) {
        guard let client = engine, !active, bs_queue_count(client) == 0 else { return }
        if bs_security_configure(client, Int32(value), "") != 0 { security = value; defaults.set(value, forKey: "security") }
    }
    func clearHistory(){guard let client=engine else{return};bs_history_clear(client);if bs_state_flush(client)==0{error=String(cString:bs_state_error(client))};updateHistory(client)}
    func setMetadata(_ value:Bool){guard let client=engine,!active,bs_queue_count(client)==0 else{return};retroMetadata=value;defaults.set(value,forKey:"retroMetadata");bs_metadata_enable(client,value ? 1:0)}
    func invitation(address:String)->String?{guard let client=engine else{return nil};var out=[CChar](repeating:0,count:256);guard bs_invitation_create(client,address,&out,out.count) != 0 else{error="Enable receiving and certificate encryption before inviting.";return nil};return String(cString:out)}
    func prepare(invitation:String){guard !active,!importing,review==nil else{return};var target=BSInvitation();guard bs_invitation_parse(invitation,&target) != 0 else{error="Invalid or expired invitation. Scan a fresh BitSkim QR code.";return};guard security != 0 else{error="Enable encryption in Settings before using a QR invitation.";return};invitationText=invitation;browseBeforeRecipient=false;destination=(wireText(target.id),wireText(target.address),target.port,"Invited client");chooseFiles()}
    func forward(_ files:[URL],to peer:MobilePeer){
        guard !active,!importing,review==nil,!files.isEmpty else{return}
        let base=received.resolvingSymlinksInPath().standardizedFileURL.path+"/"
        guard files.allSatisfy({$0.resolvingSymlinksInPath().standardizedFileURL.path.hasPrefix(base) && (try? $0.resourceValues(forKeys:[.isRegularFileKey]).isRegularFile)==true}) else{error="Choose regular received files to forward.";return}
        invitationText=nil;destination=(peer.deviceID,peer.address,peer.port,peer.name);presentReview(files)
    }
    func prepare(peer: MobilePeer) {
        guard review == nil, !active, !importing else { return }
        browseBeforeRecipient = false
        invitationText=nil;destination = (peer.deviceID.isEmpty ? nil:peer.deviceID, peer.address, peer.port, peer.name); chooseFiles()
    }
    func prepare(address: String) {
        guard let target = ConnectionTarget(address) else { error = "Enter an IPv4 address, optionally followed by :port."; return }
        guard review == nil, !active, !importing else { return }
        browseBeforeRecipient = false
        invitationText=nil;destination = (nil, target.address, target.port, ConnectionTarget.endpoint(target.address, port: target.port)); chooseFiles()
    }
    private func chooseFiles() {
        guard engine != nil, !active, !importing else { return }
        if sharedFiles.isEmpty {
            guard beginFileBrowser() else { return }
            folderPicker = false; importBrowserOpen = true; filePicker = true
        } else { presentReview(sharedFiles) }
    }
    func browseFiles(folders: Bool = false) {
        guard !importing, beginFileBrowser() else { return }
        browseBeforeRecipient = true; destination = nil; folderPicker = folders
        importBrowserOpen = true; filePicker = true
    }
    func beginFileBrowser() -> Bool {
        guard let client = engine, bs_status(client)!.pointee.active == 0 else {
            error = "Finish or cancel the current transfer before opening Files."; return false
        }
        fileBrowserRequests += 1
        bs_configure(client, UIDevice.current.model, discovery ? 1 : 0, 0)
        return true
    }
    func endFileBrowser() {
        fileBrowserRequests = max(0, fileBrowserRequests - 1)
        if let client = engine { bs_configure(client, UIDevice.current.model, discovery ? 1 : 0, fileBrowserRequests == 0 ? 1 : 0) }
    }
    func endImportBrowser() {
        guard importBrowserOpen, !importing else { return }; importBrowserOpen = false; endFileBrowser()
    }
    func imported(_ result: Result<[URL], Error>) {
        let allowDirectories = folderPicker
        switch result {
        case .failure(let failure):
            endImportBrowser()
            if (failure as NSError).code != NSUserCancelledError { error = failure.localizedDescription }
        case .success(let urls):
            guard !urls.isEmpty, urls.count <= 32 else { endImportBrowser(); error = "Choose between 1 and 32 files or folders at a time."; return }
            importing = true
            let holdForClient = browseBeforeRecipient
            let root: URL
            do { root = try sharedInbox() }
            catch { importing = false; endImportBrowser(); self.error = error.localizedDescription; return }
            let currentGeneration = generation, token = UUID()
            preparationToken = token
            Task {
                do {
                    let staged = try await Task.detached(priority: .userInitiated) {
                        var copies: [URL] = []
                        do {
                            for url in urls {
                                let access = url.startAccessingSecurityScopedResource()
                                defer { if access { url.stopAccessingSecurityScopedResource() } }
                                copies.append(try ShareInbox.stage(url, inbox: root, allowDirectories: allowDirectories))
                            }
                            return copies
                        } catch { for copy in copies { try? FileManager.default.removeItem(at: copy.deletingLastPathComponent()) }; throw error }
                    }.value
                    guard generation == currentGeneration, preparationToken == token else { refreshSharedFiles(); return }
                    importing = false; preparationToken = nil; endImportBrowser()
                    refreshSharedFiles()
                    if !holdForClient {
                        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) {
                            guard self.generation == currentGeneration else { return }
                            self.presentReview(staged)
                        }
                    }
                } catch { guard generation == currentGeneration, preparationToken == token else { return }; importing = false; preparationToken = nil; endImportBrowser(); self.error = error.localizedDescription }
            }
        }
    }
    private func presentReview(_ files: [URL]) {
        guard let destination, review == nil, !importing, let client = engine else { return }
        guard bs_queue_count(client) == 0 else { error = "Retry or cancel the queued transfer before starting another send."; return }
        guard beginFileBrowser() else { return }
        reviewLease = true; reviewCopies = files; importing = true
        let token = UUID(), currentGeneration = generation
        preparationToken = token
        let recipient = destination.name, endpoint = ConnectionTarget.endpoint(destination.address, port: destination.port)
        Task {
            do {
                let work = Task.detached(priority: .userInitiated) { try SendReview.make(recipient: recipient, urls: files, endpoint: endpoint) }; manifestWork = work
                let manifest = try await work.value
                guard preparationToken == token, generation == currentGeneration else { return }
                importing = false; preparationToken = nil; review = manifest
            } catch {
                guard preparationToken == token, generation == currentGeneration else { return }
                self.error = error.localizedDescription; closeReview()
            }
        }
    }
    func closeReview() {
        guard reviewLease else { return }
        preparationToken = nil; manifestWork?.cancel(); manifestWork = nil; importing = false
        review = nil; reviewLease = false
        let temporary = reviewCopies.filter { $0.standardizedFileURL.path.hasPrefix(imports.standardizedFileURL.path + "/") }
        removeOwned(temporary); reviewCopies = []
        endFileBrowser()
    }
    func confirmSend(_ manifest: SendReview) {
        guard review?.id == manifest.id, !importing, let client = engine, bs_status(client)!.pointee.active == 0 else { return }
        importing = true
        let token = UUID(), currentGeneration = generation
        preparationToken = token
        Task {
            do {
                let work = Task.detached(priority: .userInitiated) {
                    try SendReview.make(recipient: manifest.recipient, urls: manifest.files.map(\.url), endpoint: manifest.endpoint)
                }; manifestWork = work
                let fresh = try await work.value
                guard preparationToken == token, generation == currentGeneration, review?.id == manifest.id else { return }
                guard fresh.files.map({$0.snapshot.signature}) == manifest.files.map({$0.snapshot.signature}) else { throw messageError("The selected files changed. Review them again before sending.") }
                sendPlan = fresh.entries; reviewCopies = []; closeReview(); enqueue(fresh.files.map(\.url))
            } catch {
                guard preparationToken == token, generation == currentGeneration else { return }
                self.error = error.localizedDescription; closeReview()
            }
        }
    }
    private func enqueue(_ files: [URL]) {
        guard let client = engine, let destination else { removeOwned(files); return }
        let roots = [imports, try? sharedInbox()].compactMap { $0 }
        bs_queue_pause(client)
        do {
            for file in files {
                let ok = invitationText.map{bs_queue_invitation(client,$0,file.path)} ?? destination.peer.map { bs_queue_peer_address(client, $0, destination.address, destination.port, file.path) } ?? bs_queue_address(client, destination.address, destination.port, file.path)
                guard ok != 0 else { throw messageError(String(cString: bs_user_error(client))) }
            }
            guard bs_state_flush(client) != 0 else { throw messageError(String(cString: bs_state_error(client))) }
            for file in files { for root in roots { try ShareInbox.markQueued(file, inbox: root) } }
            sending = files; bs_queue_continue(client)
        } catch {
            bs_queue_clear(client); _ = bs_state_flush(client)
            for file in files { for root in roots {
                if let batch = ShareInbox.ownedBatch(file, inbox: root) { try? FileManager.default.removeItem(at: root.appendingPathComponent(".queued-" + batch.lastPathComponent)) }
            } }
            self.error = error.localizedDescription
        }
        sharedFiles = ((try? ShareInbox.pending(inbox: try? sharedInbox())) ?? []).filter { !sending.contains($0) }
        tick()
    }
    func refreshSharedFiles() { sharedFiles = ((try? ShareInbox.pending(inbox: try? sharedInbox())) ?? []).filter { !sending.contains($0) } }
    private func cleanupSending() {
        guard !cleanupRunning, Date().timeIntervalSince(lastCleanup) >= 2 else { return }
        let roots = [imports, try? sharedInbox()].compactMap { $0 }
        let batches = roots.flatMap { root in ShareInbox.queuedBatches(inbox: root).map { (root, $0) } }
        sending = []
        guard !batches.isEmpty else { return }
        cleanupRunning = true; lastCleanup = Date()
        Task {
            await Task.detached(priority: .utility) {
                for (root, batch) in batches { ShareInbox.removeBatch(batch, inbox: root) }
            }.value
            cleanupRunning = false; refreshSharedFiles()
        }
    }
    private func removeOwned(_ files: [URL]) {
        let roots = [imports, try? sharedInbox()].compactMap { $0 }
        let batches = Set(files.compactMap { file in roots.compactMap { ShareInbox.ownedBatch(file, inbox: $0) }.first })
        for batch in batches { ShareInbox.removeBatch(batch, inbox: batch.deletingLastPathComponent()) }
    }

    private static func lanAddresses() -> [String] {
        var first: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&first) == 0, let first else { return [] }
        defer { freeifaddrs(first) }
        var result: Set<String> = [], cursor: UnsafeMutablePointer<ifaddrs>? = first
        while let item = cursor {
            defer { cursor = item.pointee.ifa_next }
            let name = String(cString: item.pointee.ifa_name)
            guard name.hasPrefix("en") || name.hasPrefix("bridge"), let address = item.pointee.ifa_addr,
                  address.pointee.sa_family == UInt8(AF_INET), (item.pointee.ifa_flags & UInt32(IFF_UP)) != 0 else { continue }
            var host = [CChar](repeating: 0, count: Int(NI_MAXHOST))
            if getnameinfo(address, socklen_t(address.pointee.sa_len), &host, socklen_t(host.count), nil, 0, NI_NUMERICHOST) == 0 {
                result.insert(String(cString: host))
            }
        }
        return result.sorted()
    }
    func spaceReport(_ incoming: MobileOffer) -> String {
        guard matches(incoming.id), let engine else { return "Offer expired" }
        var buffer = [CChar](repeating: 0, count: 512)
        _ = bs_destination_space_report(engine, received.path, incoming.count > 0 ? 1 : 0, &buffer, buffer.count)
        return String(cString: buffer)
    }
    private func messageError(_ message: String) -> NSError { NSError(domain: "BitSkim", code: 1, userInfo: [NSLocalizedDescriptionKey: message]) }
}
