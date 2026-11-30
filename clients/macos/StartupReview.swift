import AppKit
import SwiftUI

// Uses the packaged native views/engine with a throwaway preference domain/profile.
enum MacStartupReview {
    static func run() -> Int32 {
        let arguments = CommandLine.arguments
        let output: URL
        if let index = arguments.firstIndex(of: "--review-output"), index + 1 < arguments.count {
            output = URL(fileURLWithPath: arguments[index + 1], isDirectory: true)
        } else { output = FileManager.default.temporaryDirectory.appendingPathComponent("BitSkim-native-review-" + UUID().uuidString, isDirectory: true) }
        let profile = output.appendingPathComponent("Profile-" + UUID().uuidString, isDirectory: true)
        let domain = "org.bitskim.native-review." + UUID().uuidString
        guard let defaults = UserDefaults(suiteName: domain) else { return 1 }
        defer { defaults.removePersistentDomain(forName: domain); try? FileManager.default.removeItem(at: profile) }
        do {
            try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
            let received = profile.appendingPathComponent("Received", isDirectory: true)
            try FileManager.default.createDirectory(at: received, withIntermediateDirectories: true)
            defaults.set("Native review", forKey: "name"); defaults.set(false, forKey: "visible"); defaults.set(false, forKey: "receiving")
            defaults.set(false, forKey: "keepInMenuBar"); defaults.set(received.path, forKey: "folder")
            guard Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String == "0.3" else { throw fail("Packaged application version is not 0.3") }
            try autoreleasepool {
                let model = ClientModel(defaults: defaults, storageDirectory: profile)
                guard String(cString:bs_build_id()).range(of:"^[a-f0-9]{12}$",options:.regularExpression) != nil else { throw fail("Source build identity missing") }
                model.retainedFolder=received.path;model.retainedReport="2 recognized partial files contain 6144 bytes, with about 8192 bytes allocated. Completed files are kept.";model.retainedCount=2;model.retainedPhase=2;model.retainedItems=["Nested/Example.bin · 4 KiB",String(repeating:"Long folder name/",count:8)+"Möte.txt · 2 KiB"]
                guard model.engine != nil else { throw fail("Native listener/security initialization failed. Close another BitSkim copy and retry.") }
                RunLoop.current.run(until: Date().addingTimeInterval(0.12))
                guard model.status.lowercased().contains("ready") else { throw fail("Native startup status: " + model.status) }
                let preview = try previewFixture(profile)
                defer { bs_destroy(preview.sender); bs_destroy(preview.receiver) }
                model.saveFavorite(Peer(id: String(repeating: "b", count: 32) + ":127.0.0.1", name: "Saved QA receiver with a long client name", platform: "macOS audit", address: "127.0.0.1", port: preview.port))
                RunLoop.current.run(until: Date().addingTimeInterval(0.15))
                guard model.favorites.count == 1, bs_favorite_count(model.engine!) == 1 else { throw fail("Saved favorite did not appear in the native view") }
                let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 560, height: 480), styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
                window.title = "BitSkim native review"; window.isReleasedWhenClosed = false
                defer { window.contentView = nil; window.close() }
                for theme in AppTheme.all {
                    model.themeID = theme.id
                    let screens: [(String, AnyView, NSSize)] = [
                        ("main", AnyView(MainView(model: model)), NSSize(width: 420, height: 380)),
                        ("preferences", AnyView(PreferencesView(model: model, close: {})), NSSize(width: 620, height: 650)),
                        ("tools", AnyView(TransferToolsView(model: model)), NSSize(width: 720, height: 620)),
                        ("retained", AnyView(RetainedFilesView(model:model)), NSSize(width:620,height:500)),
                        ("destination-preview", AnyView(DestinationPreviewRows(state:preview.state,theme:theme)), NSSize(width:620,height:380))
                    ]
                    for (name, view, size) in screens {
                        let host = NSHostingView(rootView: view); window.setContentSize(size); window.contentView = host
                        window.orderFront(nil); host.layoutSubtreeIfNeeded()
                        RunLoop.current.run(until: Date().addingTimeInterval(0.06))
                        guard let image = host.bitmapImageRepForCachingDisplay(in: host.bounds) else { throw fail("Native view did not render: " + name) }
                        host.cacheDisplay(in: host.bounds, to: image)
                        guard image.pixelsWide > 0, image.pixelsHigh > 0, let png = image.representation(using: .png, properties: [:]) else { throw fail("Native render is empty: " + name) }
                        try png.write(to: output.appendingPathComponent(theme.id + "-" + name + ".png"))
                    }
                }
                guard try FileManager.default.contentsOfDirectory(atPath: preview.destination.path) == ["REPORT.TXT"],
                      try Data(contentsOf: preview.destination.appendingPathComponent("REPORT.TXT")) == Data("Original must stay unchanged".utf8),
                      bs_status(preview.receiver)!.pointee.awaiting_decision != 0 else { throw fail("Native preview changed the destination before approval") }
                guard bs_queue_count(model.engine!) == 0 else { throw fail("Native review queued unexpected work") }
            }
            let result = "PASS native Mac 0.3 bundle version, isolated startup/TLS identity, saved favorite and read-only destination preview; main/preferences/tools/retained/preview render in all eight themes, no queued sends\n"
            try result.write(to: output.appendingPathComponent("native-review.txt"), atomically: true, encoding: .utf8)
            print(result, terminator: ""); return 0
        } catch { fputs("FAIL native Mac review: \(error.localizedDescription)\n", stderr); return 1 }
    }
    private struct PreviewFixture {
        let sender: OpaquePointer
        let receiver: OpaquePointer
        let port: UInt16
        let destination: URL
        let state: DestinationPreviewState
    }
    private static func fixtureEngine(_ identity: String) throws -> (OpaquePointer, UInt16) {
        func store<T>(_ value: String, _ target: inout T) {
            withUnsafeMutableBytes(of: &target) { buffer in
                precondition(value.utf8.count < buffer.count)
                buffer.copyBytes(from: value.utf8)
            }
        }
        for _ in 0..<20 {
            var config = BSConfig()
            config.port = UInt16.random(in: 49152...64000)
            config.receiving = 1
            store("Native preview audit", &config.name)
            store("macOS audit", &config.platform)
            store(identity, &config.id)
            store("127.0.0.1", &config.bind_address)
            if let engine = bs_create_manual(&config, nil, nil) { return (engine, config.port) }
        }
        throw fail("Could not allocate an isolated loopback preview fixture")
    }
    private static func previewFixture(_ profile: URL) throws -> PreviewFixture {
        let (sender, _) = try fixtureEngine(String(repeating: "a", count: 32))
        let receiver: OpaquePointer
        let port: UInt16
        do { (receiver, port) = try fixtureEngine(String(repeating: "b", count: 32)) }
        catch { bs_destroy(sender); throw error }
        do {
            bs_batch_enable(receiver, 1)
            let destination = profile.appendingPathComponent("Preview destination", isDirectory: true)
            try FileManager.default.createDirectory(at: destination, withIntermediateDirectories: true)
            try Data("Original must stay unchanged".utf8).write(to: destination.appendingPathComponent("REPORT.TXT"))
            let names = ["REPORT.TXT", "report.txt", "Meeting notes – café.txt", String(repeating: "Long meeting notes ", count: 5) + ".txt"]
            for (index, name) in names.enumerated() {
                let folder = profile.appendingPathComponent("Source-\(index)", isDirectory: true)
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                let file = folder.appendingPathComponent(name)
                try Data(repeating: UInt8(index), count: 31).write(to: file)
                guard bs_queue_address(sender, "127.0.0.1", port, file.path) == 1 else { throw fail("Could not queue preview fixture") }
            }
            func pump(_ ready: () -> Bool) throws {
                let deadline = Date().addingTimeInterval(8)
                while Date() < deadline {
                    bs_service(sender, 2); bs_service(receiver, 2)
                    if ready() { return }
                    Thread.sleep(forTimeInterval: 0.001)
                }
                throw fail("Native destination preview timed out")
            }
            try pump { bs_status(receiver)!.pointee.awaiting_decision != 0 }
            bs_conflict_policy(receiver, Int32(BS_CONFLICT_SKIP))
            guard bs_preflight_begin(receiver, destination.path, 0) == 1 else { throw fail("Native destination preview did not start") }
            var progress = BSPreflightProgress()
            try pump { bs_preflight_progress(receiver, &progress) == 1 && progress.complete != 0 }
            guard progress.total == 4, progress.skipped >= 1, progress.possible_collisions >= 1, progress.unicode_names == 1, progress.blocked == 0 else { throw fail("Native destination preview missed its fixture warnings") }
            let state = DestinationPreviewState(engine: receiver, serial: bs_transfer_serial(receiver), total: 4)
            state.refresh()
            guard state.ready, state.row(0).contains("skip"), state.row(1).contains("collision") else { throw fail("Native preview rows are incomplete") }
            return PreviewFixture(sender: sender, receiver: receiver, port: port, destination: destination, state: state)
        } catch {
            bs_destroy(sender); bs_destroy(receiver); throw error
        }
    }

    private static func fail(_ message: String) -> NSError { NSError(domain: "BitSkimNativeReview", code: 1, userInfo: [NSLocalizedDescriptionKey: message]) }
}
