import SwiftUI
import UniformTypeIdentifiers

@main struct BitSkimMobileApp: App {
    @StateObject private var client = IOSClient()
    @AppStorage("appearanceTheme") private var themeID = "mocha"
    @Environment(\.scenePhase) private var phase
    var body: some Scene {
        WindowGroup {
#if DEBUG
            if ProcessInfo.processInfo.arguments.contains("--review-accessibility-check") { ReviewAccessibilityHarness() }
            else { clientHome }
#else
            clientHome
#endif
        }
    }
    private var clientHome: some View {
            MobileHome(client: client)
                .environment(\.mobileTheme, MobileTheme.resolve(themeID))
                .tint(MobileTheme.resolve(themeID)?.accent ?? .accentColor)
                .preferredColorScheme(MobileTheme.resolve(themeID).map { $0.dark ? .dark : .light })
                .onAppear { client.start() }
                .onChange(of: phase) { state in
                    if state == .active { client.start(); client.refreshSharedFiles() }
                    else if state == .background { client.stop() }
                }
    }

}

struct MobileHome: View {
    @Environment(\.mobileTheme) private var theme
    @ObservedObject var client: IOSClient
    @State private var address = ""
    @State private var scanQR=false
    @State private var clearHistory=false
    @State private var scannedInvitation=""
    @State private var selectedTab = "clients"
    @AppStorage("appearanceTheme") private var themeID = "mocha"
    var body: some View {
        TabView(selection: $selectedTab) {
            NavigationStack {
                MobileList {
                    Section {
                        Label("BitSkim 0.3 · Experimental", systemImage: "arrow.left.arrow.right")
                        Text("Keep BitSkim open to receive. Incoming files are saved in Files → On My iPhone/iPad → BitSkim → Received.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                    if !client.sharedFiles.isEmpty {
                        Section("Ready to send · \(client.sharedFiles.count) \(client.sharedFiles.count == 1 ? "file" : "files")") {
                            ForEach(client.sharedFiles, id: \.self) { Text($0.lastPathComponent) }
                            Text("Choose a computer below to send these files.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                        }
                    }
                    if !client.favorites.isEmpty {Section("Favorites"){
                        ForEach(client.favorites){peer in Button{client.prepare(peer:peer)}label:{VStack(alignment:.leading){Text(peer.name);Text(ConnectionTarget.endpoint(peer.address,port:peer.port)).font(.caption.monospaced())}}.disabled(client.active || client.importing).swipeActions{Button("Remove",role:.destructive){client.removeFavorite(peer)}}}
                        Text("Saved addresses are checked when connecting. Saving does not trust a device.").font(.footnote)
                    }}
                    Section("Nearby clients") {
                        ForEach(PeerCatalog.computers(client.peers)) { computer in
                            if computer.endpoints.count == 1, let peer = computer.endpoints.first {
                                Button { client.prepare(peer: peer) } label: { ComputerRow(computer: computer) }
                                    .buttonStyle(.plain).disabled(client.active || client.importing)
                                    .contextMenu{Button("Save to Favorites"){client.saveFavorite(peer)}}
                            } else {
                                Menu {
                                    ForEach(computer.endpoints) { peer in
                                        Button(ConnectionTarget.endpoint(peer.address, port: peer.port)) { client.prepare(peer: peer) }
                                        Button("Favorite "+ConnectionTarget.endpoint(peer.address,port:peer.port)){client.saveFavorite(peer)}
                                    }
                                } label: { ComputerRow(computer: computer) }
                                    .disabled(client.active || client.importing)
                            }
                        }
                        if client.peers.isEmpty {
                            Text(client.discovery ? "No computers found. Check Local Network permission, Wi-Fi and the other computer’s firewall." : "This build uses manual connections. Enter the computer’s IPv4 address below.")
                                .font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                        }
                        if client.discovery { Button("Refresh clients") { client.refresh() } }
                    }
                    Section("Receive on this device") {
                        ForEach(client.addresses, id: \.self) { ip in Text(verbatim: ConnectionTarget.endpoint(ip, port: client.listeningPort)).monospaced().textSelection(.enabled) }
                        if client.addresses.isEmpty { Text("Connect to Wi-Fi to see a local receiving address.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary) }
                        Text("Enter this address on the sending computer. BitSkim must stay open.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                    Section("QR connection") {
                        Button("Scan connection QR"){scanQR=true}.disabled(client.active || client.importing)
                        NavigationLink("Show my connection QR"){MobileInvitation(client:client)}
                    }
                    Section("Connect by IP") {
                        TextField("192.168.1.20 or 192.168.1.20:46440", text: $address)
                            .keyboardType(.numbersAndPunctuation).textInputAutocapitalization(.never).autocorrectionDisabled()
                        Button(client.sharedFiles.isEmpty ? "Choose from Files" : "Send shared files") { client.prepare(address: address) }
                            .disabled(client.active || client.importing || address.isEmpty)
                        Button("Save address to Favorites"){client.saveFavorite(address:address)}.disabled(address.isEmpty)
                        Text("Files can come from iCloud Drive or any cloud location enabled in Files.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                        Text("Use the receiving computer’s LAN address. It must be running BitSkim and allow incoming connections.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                    Section("Transfer") {
                        Text(client.status)
                        if client.recoveryActions & UInt32(BS_ERROR_RETRY) != 0 { Button("Retry") { client.retryFailure() } }
                        if client.recoveryActions & UInt32(BS_ERROR_TEST_CONNECTION) != 0 { Button("Test connection") { client.testFailureConnection() } }
                        if client.importing { ProgressView("Preparing files…") }
                        if client.active {
                            Text(client.progress.filename).font(.headline).lineLimit(2)
                            if !client.progress.position.isEmpty { Text(client.progress.position).font(.caption) }
                            ProgressView(value: Double(min(client.transferred, client.total)), total: Double(max(client.total, 1)))
                            Text("\(MobileProgress.size(UInt64(client.transferred))) / \(MobileProgress.size(UInt64(client.total)))").font(.caption).monospacedDigit()
                            Text("\(MobileProgress.size(client.progress.rate))/s · \(client.progress.overallTotal == 0 ? "Current item: " : "")\(client.progress.timeRemaining)").font(.caption).monospacedDigit()
                            if client.progress.overallTotal > 0 {
                                ProgressView("Overall batch", value: Double(client.progress.overallDone), total: Double(client.progress.overallTotal))
                                Text("\(MobileProgress.size(client.progress.overallDone)) / \(MobileProgress.size(client.progress.overallTotal)) overall").font(.caption)
                            } else { Text(client.progress.summary).font(.caption) }
                            Button("Cancel transfer", role: .destructive) { client.cancel() }
                        }
                        if !client.active && client.progress.queued > 0 {
                            Text(client.progress.paused ? "Transfer queue paused." : "Waiting for the next file.").font(.caption)
                            Button("Cancel queued transfer", role: .destructive) { client.cancel() }
                        }
                        Button("Retry queued transfer") { client.retry() }.disabled(client.active)
                    }
                }
                .navigationTitle("BitSkim")
            }.tabItem { Label("Clients", systemImage: "network") }.tag("clients")
            NavigationStack {
                MobileList {
                    Section("Browse files to send") {
                        Button("Browse Files", systemImage: "doc") { client.browseFiles() }
                            .disabled(client.active || client.importing)
                        Button("Choose Folder", systemImage: "folder") { client.browseFiles(folders: true) }
                            .disabled(client.active || client.importing)
                        if client.importing { ProgressView("Preparing files…") }
                    }
                    Section("Ready to send") {
                        ForEach(client.sharedFiles, id: \.self) { file in Label(file.lastPathComponent, systemImage: "doc") }
                        if client.sharedFiles.isEmpty { Text("No files selected.").foregroundStyle(theme?.muted ?? Color.secondary) }
                        else { Button("Choose a client") { selectedTab = "clients" } }
                    }
                }.navigationTitle("Files")
            }.tabItem { Label("Files", systemImage: "folder") }.tag("files")
            NavigationStack { ReceivedFiles(folder: client.received, client: client) }.tabItem { Label("Received", systemImage: "tray.and.arrow.down") }.tag("received")
            NavigationStack {
                MobileList {
                    Section("Appearance") {
                        NavigationLink(destination: MobileThemeSettings()) {
                            HStack { Text("Theme"); Spacer(); Text(MobileTheme.resolve(themeID)?.name ?? "Follow system").foregroundStyle(theme?.muted ?? Color.secondary) }
                        }
                        Text("Applies to all BitSkim screens and is remembered on this device.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                    Section("Files and cloud storage") {
                        DisclosureGroup("iCloud Drive, Dropbox and OneDrive") {
                            Text("Install and sign in to your cloud app. In Files, open Browse → … → Edit and enable the provider. Pick a computer in BitSkim, then choose files from that location.")
                            Text("For received files or folders, open Received → … → Save to Files. BitSkim keeps the original; the provider handles cloud syncing.")
                            Link("Files setup guide", destination: URL(string: "https://support.apple.com/en-ie/102238")!)
                        }
                    }
                    Section("Retro files") {
                        Toggle("Preserve file dates and retro metadata",isOn:Binding(get:{client.retroMetadata},set:{client.setMetadata($0)})).disabled(client.active || client.progress.queued>0)
                        Text("Retains optional Amiga attributes/comments and RISC OS filetypes in a .bskmeta companion for onward transfer.").font(.footnote)
                    }
                    Section("Encryption") {
                        Picker("Mode", selection: Binding(get: { client.security }, set: { client.setSecurity($0) })) {
                            Text("Disabled").tag(0); Text("Prefer encryption").tag(1); Text("Require encryption").tag(2)
                        }.disabled(client.active)
                        Text("Prefer can use plaintext with older clients. Require rejects plaintext. Compare the full code on both computers before trusting a device.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                    Section {
                        Button("Clear saved transfer history…",role:.destructive){clearHistory=true}
                        NavigationLink("Retained partial files",destination:MobileRetainedFiles(client:client))
                        NavigationLink("Diagnostics", destination: MobileDiagnostics(client: client))
                    }
                    Section {
                        Link("Website", destination: URL(string: "https://bitskim.retrocs.org")!)
                        Link("Source code", destination: URL(string: "https://github.com/retrocs-org/bitskim")!)
                        Text("BitSkim 0.3 · Build " + String(cString:bs_build_id())).textSelection(.enabled)
                        Text("Experimental iPhone/iPad client. No always-on background receiving.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                }.navigationTitle("Settings")
            }.tabItem { Label("Settings", systemImage: "gearshape") }.tag("settings")
        }
        .onChange(of: selectedTab) { tab in
            if tab == "files", !client.active, !client.importing { client.browseFiles() }
        }
        .onOpenURL{url in scannedInvitation=url.absoluteString}
        .onChange(of:scannedInvitation){value in if !value.isEmpty{client.prepare(invitation:value);scannedInvitation=""}}
        .sheet(isPresented:$scanQR,onDismiss:{if !scannedInvitation.isEmpty{let value=scannedInvitation;scannedInvitation="";client.prepare(invitation:value)}}){MobileQRScanner{value in scanQR=false;DispatchQueue.main.asyncAfter(deadline:.now()+0.5){client.prepare(invitation:value)}}}
        .confirmationDialog("Clear saved transfer history?",isPresented:$clearHistory,titleVisibility:.visible){Button("Clear history",role:.destructive){client.clearHistory()}}message:{Text("Files and queued transfers are kept.")}
        .sheet(isPresented: $client.filePicker) {
            FileProviderImport(folders: client.folderPicker) { result in
                client.filePicker = false; client.imported(result)
            }
        }
        .onChange(of: client.filePicker) { shown in if !shown { client.endImportBrowser() } }
        .sheet(item: $client.review, onDismiss: { client.closeReview() }) { review in
            SendReviewScreen(client: client, review: review)
        }
        .sheet(item: $client.offer) { incoming in IncomingOffer(client: client, incoming: incoming).interactiveDismissDisabled() }
        .alert("BitSkim", isPresented: Binding(get: { client.error != nil }, set: { if !$0 { client.error = nil } })) {
            Button("OK") { client.error = nil }
        } message: { Text(client.error ?? "") }
    }
}
struct MobileThemeSettings: View {
    @AppStorage("appearanceTheme") private var themeID = "mocha"
    var body: some View {
        MobileList {
            themeButton(id: "system", name: "Follow system", color: .primary)
            ForEach(MobileTheme.all) { theme in
                themeButton(id: theme.id, name: theme.name, color: theme.accent)
            }
        }.navigationTitle("Theme")
    }
    private func themeButton(id: String, name: String, color: Color) -> some View {
        Button {
            var transaction = Transaction(); transaction.disablesAnimations = true
            withTransaction(transaction) { themeID = id }
        } label: {
            HStack {
                Circle().fill(color).frame(width: 20, height: 20).accessibilityHidden(true)
                Text(name); Spacer()
                if (MobileTheme.resolve(themeID) == nil ? "system" : themeID) == id {
                    Image(systemName: "checkmark").accessibilityHidden(true)
                }
            }
        }.buttonStyle(.plain)
        .accessibilityAddTraits((MobileTheme.resolve(themeID) == nil ? "system" : themeID) == id ? .isSelected : [])
    }
}
struct MobileDiagnostics: View {
    @State private var testAddress = ""
    @State private var localAddress = ""
    @Environment(\.mobileTheme) private var theme
    @ObservedObject var client: IOSClient
    var body: some View {
        MobileList {
            Section("Transfer recovery") {
                Text(client.recoveryReport()).font(.system(.caption,design:.monospaced)).textSelection(.enabled)
                if client.recoveryActions & UInt32(BS_ERROR_RETRY) != 0 { Button("Retry outgoing file") { client.retryFailure() } }
                if client.progress.paused && client.progress.queued>0 { Button("Continue reviewed queue") { client.retry() } }
            }
            Section("Support") { NavigationLink("Preview and share report",destination:MobileSupportReport(client:client)) }
            Section("Connection assistant") {
                TextField("IPv4 address or IPv4:port",text:$testAddress).textInputAutocapitalization(.never).autocorrectionDisabled()
                Picker("Local address for this test",selection:$localAddress) {
                    Text("Automatic route").tag("")
                    ForEach(Array(Set(client.addresses.compactMap { $0.split(separator:":").first.map(String.init) })).sorted(),id:\.self) { Text($0).tag($0) }
                }
                Button("Test connection without sending a file") { client.testConnection(testAddress,from:localAddress) }
                Text(client.connectionGuide()).font(.caption).textSelection(.enabled)
            }
            Section("Device pairing") { PairingControls(client: client) }
            Section("Recent transfers") {
                ForEach(client.history) { entry in
                    VStack(alignment: .leading, spacing: 5) {
                        Text(entry.name).font(.headline)
                        Text(entry.message)
                        Text(entry.integrity).font(.caption).foregroundStyle(theme?.muted ?? Color.secondary)
                    }
                }
                if client.history.isEmpty { Text("No saved transfers.") }
            }
            Section("Connection report") {
                Text(client.diagnostics).font(.system(.caption, design: .monospaced)).textSelection(.enabled)
            }
        }.navigationTitle("Diagnostics")
    }
}
struct ComputerRow: View {
    @Environment(\.mobileTheme) private var theme
    let computer: MobileComputer
    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "desktopcomputer").foregroundStyle(.tint)
            VStack(alignment: .leading, spacing: 4) {
                Text(computer.name).foregroundStyle(theme?.text ?? Color.primary)
                Text(computer.platform).font(.caption).foregroundStyle(theme?.muted ?? Color.secondary)
                if computer.endpoints.count == 1, let peer = computer.endpoints.first {
                    Text(verbatim: ConnectionTarget.endpoint(peer.address, port: peer.port)).font(.caption).foregroundStyle(theme?.muted ?? Color.secondary)
                } else { Text("\(computer.endpoints.count) network addresses · choose one").font(.caption).foregroundStyle(theme?.muted ?? Color.secondary) }
            }
        }
    }
}
struct PairingControls: View {
    @Environment(\.mobileTheme) private var theme
    @ObservedObject var client: IOSClient
    var body: some View {
        if client.code.isEmpty { Text("Pair during an encrypted transfer. Both screens must show the same full code.").font(.footnote) }
        else {
            Text(client.code).font(.system(.title3, design: .monospaced)).textSelection(.enabled)
            if client.trusted { Label("Saved device identity matches", systemImage: "checkmark.shield") }
            else {
                TextField("Code from the other computer", text: $client.otherCode).textInputAutocapitalization(.characters).autocorrectionDisabled()
                Button("Trust this device") { client.trust() }.disabled(client.otherCode.isEmpty)
            }
        }
    }
}
struct IncomingOffer: View {
    @Environment(\.mobileTheme) private var theme
    @ObservedObject var client: IOSClient
    let incoming: MobileOffer
    @State private var resumeExisting=false
    var body: some View {
        NavigationStack {
            MobileList {
                Section {
                    Text("\(incoming.peer) wants to send \(incoming.count > 0 ? "a collection" : incoming.name)")
                    Text("Computer names are not verified. Existing files are preserved with safe renamed destinations.").font(.footnote).foregroundStyle(theme?.muted ?? Color.secondary)
                }
                Section("Device identity") { PairingControls(client: client) }
                if incoming.count > 0 {
                    Section("Files and folders · \(incoming.count) items") {
                        ForEach(0..<incoming.count, id: \.self) { index in Text(client.previewEntry(index,serial:incoming.id)).font(.caption).textSelection(.enabled) }
                    }
                } else { Section("File") { Text(incoming.name); Text("\(incoming.size) bytes") } }
                Section {
                    Text("Save into BitSkim’s Received folder, available in Files.")
                    Text(client.spaceReport(incoming)).font(.caption).foregroundStyle(theme?.muted ?? Color.secondary)
                    if let error = client.error { Text(error).foregroundStyle(.red) }
                    if incoming.count>0 {Text(client.preflightReport).font(.caption).textSelection(.enabled)}
                    Button(resumeExisting ? "Verify and resume":"Accept and receive") { client.accept(incoming,resumeExisting:resumeExisting) }.disabled(incoming.count>0 && !client.preflightReady)
                    if client.canResumeFolder(incoming) {
                        Text("Resume checks matching completed files and partial data. Differences stop the job; other files are kept.").font(.caption)
                        Toggle("Resume existing folder",isOn:$resumeExisting)
                    }
                    Button("Decline", role: .destructive) { client.decline(incoming) }
                }
            }.navigationTitle("Incoming transfer")
            .onAppear{client.beginPreflight(incoming,resume:resumeExisting)}
            .onChange(of:resumeExisting){value in client.beginPreflight(incoming,resume:value)}
        }
    }
}

struct MobileRetainedFiles: View {
    @ObservedObject var client: IOSClient
    @State private var confirmation=false
    @State private var reviewed: UInt=0
    var body: some View {
        MobileList {
            Section { Text(client.retainedReport.isEmpty ? "Review the Received folder for interrupted transfers." : client.retainedReport);Text("Completed files are kept. Removing checkpoints discards their resume progress.").font(.footnote) }
            Section("Reviewed files") { ForEach(Array(client.retainedItems.enumerated()),id:\.offset) { _,item in Text(item).font(.caption).textSelection(.enabled) } }
            Section {
                Button("Scan Received again"){client.scanRetainedFiles()}.disabled(client.active || client.progress.queued>0 || client.retainedPhase==3)
                Button("Remove reviewed partial files…",role:.destructive){reviewed=client.retainedSerial;confirmation=true}.disabled(client.retainedPhase != 2 || client.retainedCount==0 || client.active || client.progress.queued>0)
                if let error=client.error {Text(error).foregroundStyle(.red)}
            }
        }.navigationTitle("Retained partial files").onAppear {client.scanRetainedFiles()}.onDisappear {client.closeRetainedFiles()}
        .alert("Remove \(client.retainedCount) partial files?",isPresented:$confirmation){Button("Keep files",role:.cancel){};Button("Remove partials",role:.destructive){client.removeRetainedFiles(reviewed)}} message: {Text("You will lose their resume progress. Completed files are kept; changed or locked checkpoints are preserved.")}
    }
}

struct MobileSupportReport: View {
    @ObservedObject var client: IOSClient
    @State private var names = false
    @State private var addresses = false
    @State private var paths = false
    @State private var preview = ""
    private var flags: UInt32 { (names ? 1 : 0) | (addresses ? 2 : 0) | (paths ? 4 : 0) }
    var body: some View {
        MobileList {
            Section("Choose what to include") {
                Toggle("Hostnames", isOn:$names)
                Toggle("Network addresses", isOn:$addresses)
                Toggle("Paths and filenames", isOn:$paths)
                Text("These fields can identify your devices and files. Credentials, pairing codes and device IDs are always excluded. Review the preview before sharing; nothing is uploaded automatically.")
            }
            Section("Report preview") {
                Text(preview.isEmpty ? "Report unavailable." : preview).font(.system(.caption,design:.monospaced)).textSelection(.enabled)
                Button("Refresh preview") { preview=client.supportReport(flags) }
                if !preview.isEmpty { ShareLink(item:preview) { Label("Share this preview",systemImage:"square.and.arrow.up") } }
            }
        }.navigationTitle("Support report").onAppear { preview=client.supportReport(flags) }.onChange(of:flags) { _ in preview=client.supportReport(flags) }
    }
}
