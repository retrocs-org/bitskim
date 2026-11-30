# Changelog

## 0.3 — 2026-11-30

### Features

- Added optional AmiNotis notifications to the Amiga client, with grouped transfer results, a persisted Notifications preference, nonblocking native service calls and graceful unavailable-service handling.

- Added read-only destination previews for incoming collections on macOS, Windows, Linux, iOS and Android, with mapped filenames, existing/skipped files, possible collisions and blocked limits before approval.
- Added persistent favorite clients on those clients, including manual IPv4 endpoints usable without discovery while retaining saved-ID and TLS checks.
- Added a compiled, source-only classic PowerPC Mac OS 8/9 single-file MacTCP prototype with exclusive receive staging and CRC32/readback checks; native validation remains pending.
- Added a native Windows 3.x installer with package verification, staged updates, Program Manager shortcuts and ownership-checked removal that preserves changed files and user data; its versioned ZIP/checksum is included in the coordinated 0.3 release.
- Added previewed support reports on macOS, Windows, Linux, iOS and Android with independent opt-ins for names, addresses and paths; credentials, trust codes, device IDs and raw errors are excluded.
- Added an isolated Windows for Workgroups 3.11/TCP-IP test environment with repeatable build/run commands, single-instance protection and optional NAT receive tests.
- Aminet preflight checks the published package version and obsolete filenames, with explicit replacement metadata for older archives.

### Enhancements

- Added approved-receive storage-failure fuzzing for short writes, close/readback/commit failures, replacement restoration, competing writers, disconnects, checkpoint recovery and reviewed cleanup; deterministic fault cases run in the regression suite.
- Added repeatable synthetic mobile/provider fixtures and hash verification with an explicit physical-device acceptance matrix.
- Native Windows 0.2-to-0.3 upgrade, running-client refusal, uninstall/reinstall and retained-partial cleanup passed with live settings preserved in the isolated test product.

- Native Mac review renders saved clients and a real read-only destination preview in all eight themes, checking that originals stay unchanged.
- Extended bidirectional protocol interoperability coverage to both released 0.1 and 0.2 engines, including encrypted/plain transfers, folders, cancellation and conflict handling.
- Added native Win16 core/platform checks for directed discovery, cancellation, insufficient/full disks, DOS filename boundaries and post-error transfers using a disposable FAT image. Real LAN broadcasts and bidirectional transfers also pass through the existing shared Wi-Fi bridge; other Winsock stacks/hardware remain unverified.
- Added shared recovery summaries and connection guidance, with explicit source-interface TCP probes on macOS/iOS and no file payload sent by the connection test.
- Made native Win16 diagnostics scrollable and added keyboard access keys. Manual-IP empty and binary transfers passed in both directions; other Winsock stacks and physical hardware remain unverified.
- Started the 0.3 development cycle with synchronized client, mobile build, installer and package metadata; published 0.2 compatibility evidence remains version-specific.
- Documented the next-release plan and the full Aminet metadata, packaging, update and content-review policy.

### Bugs

- Corrected stale documentation for file-date preservation, legacy-sender readback and RISC OS metadata, and separated implementation status from pending native acceptance.
- The isolated Windows installer review now derives its version labels from the actual baseline instead of hardcoding 0.1.

- GitHub publication receipts now use the verified final release URL rather than the original draft URL.
- Open Watcom function segmentation keeps the expanded shared core within 16-bit code-segment limits.
- Corrected Win16 control instance ownership and used a bounded native scrolling diagnostics view instead of relying on a multiline edit buffer in the constrained local heap.
- Fixed the Win16 linker preset overriding the stack to 8 KB and causing a native shutdown fault; the final NE image now requires a 32 KB stack and retains stack checks.
- Aminet generation and upload checks reject overlong short descriptions, invalid readme metadata, mismatched filenames and failed archive integrity before transferring files.

## 0.2 — 2026-11-27

### Features

- Absolute negotiation and file-list deadlines stop partial-frame trickle attacks without shortening recipient approval or active transfer verification.
- Android provider staging preserves an available original file modification date, including files inside selected folders.
- macOS pairing keys use Keychain; modern Windows keys use user-scoped DPAPI. Legacy plaintext settings migrate only after verified storage, and storage errors fail closed.
- Stable typed error codes and an explicit written-file verification API; remote error wording cannot choose local recovery actions.
- Negotiated collection connections reuse the same socket for successive files, retain per-file readback verification, and fall back to separate connections for older clients.
- Explicit recovery of interrupted folders from a trusted encrypted peer: re-approve the manifest, verify completed files and partial prefixes, preserve mismatches and unlisted files, then receive remaining data.
- Experimental Windows 3.x development client with native Win16/Winsock 1.1 build and import checks. Classic Mac OS 8/9 compiler/SDK preparation is documented; its network client is not ready.
- Opt-in file modification-date preservation, negotiated per transfer with content-bound records, verified temporary-file restoration and explicit success/failure receipts; disabled and older peers retain the original transfer protocol.
- Contextual recovery guidance for transfer errors, safe current-transfer retry actions and connection/folder shortcuts while retaining raw diagnostic errors.
- One maintained compatibility record generates the README, validation summary and public support table, distinguishing completed checks from unverified platforms.
- iOS and Android native folder selection with read-only provider staging, nested/empty directory preservation, full content review and explicit send confirmation.
- Linux desktop completion/failure notifications with grouped results, verified-receipt counts, Open folder and a saved per-profile notification preference.
- Linux GTK desktop and separate headless CLI for arm64/x86-64, with discovery, file/folder approval, TLS pairing, disk verification, saved queues/history, shared themes, diagnostics and QR invitations.
- Saved outgoing queues and eight recent results; restored work stays paused until explicit Continue, with mobile staging retained across restart.
- Android approved active transfers continue while minimized through a visible foreground notification with Cancel. Idle receiving still needs the app open.
- Five-minute QR connection invitations on modern desktop/mobile clients, mobile scanning, TLS fingerprint/device checks and receiver-validated tokens before file offers.
- Opt-in Amiga attributes/comments and RISC OS filetypes, native restoration, content-bound companions for onward transfers and adjacent .info inclusion in queued collections.

- Experimental source-only Android client: native Clients/Files/Received/Settings tabs, standard document-provider selection, review before sending, foreground receiving, TLS/device trust, written-file verification, progress, session diagnostics and Mocha/shared themes.
- iOS review-before-send with recipient address, filenames, total size and explicit confirmation; changed files require another review.
- iOS current-file progress, recent speed, remaining-time estimates and overall outgoing batch progress.
- iOS received-file Quick Look previews, filename search, safe rename, confirmed deletion and multiple-item sharing/export.
- iOS persistent themes using the eight desktop palettes or system appearance; Settings with separate Theme and Diagnostics pages.
- iOS Clients and Files tabs let you browse enabled Files providers before choosing a recipient; opening Files launches Apple’s standard picker without forcing an app folder.
- iOS `--run`, device selection and device listing for local build/install/launch, with a separate test listening port so the Mac desktop client can run alongside it.
- iOS build switch `--multicast=off|on` keeps discovery, compiler flags and entitlements consistent; manual IP connections remain available when disabled.
- Experimental source-only iPhone/iPad client with native file import/receive, shared-inbox extension, manual IPv4, optional broadcast discovery, TLS/device trust and transfer history. Device signing and physical-device validation remain pending.
- Written-file CRC32 readback verification for incoming files from legacy peers, without changing their receipt protocol.
- Discovery activity counters, search state, last peer-packet age and network troubleshooting guidance.
- Consistent peer compatibility hints for folders, filename limits, receiving state, verification and encryption.

### Enhancements

- About/Settings and diagnostics show a short source build fingerprint, stable across checkout paths and available without Git metadata.
- Folder recovery distinguishes checking existing content from transferring remaining data, with verified/resumed/received/remaining counts and checked-byte progress.
- Explicit retained-partial review shows recognized files and allocated space, requires confirmation, blocks concurrent transfers and preserves completed, changed, locked, linked and unrecognized files.
- Mobile send reviews keep Send/Cancel visible while folder contents scroll, wrap full paths, support large text and provide explicit accessibility labels and keyboard cancellation.
- Isolated native Mac view/startup checks and Windows installer wizard acceptance tools support review of packaged applications without changing existing user profiles.
- Mobile folder reviews use bounded manifests and background hashing; changed content requires a new review, and provider copy failures leave originals untouched.
- Standalone Linux build/install commands, checked desktop/CLI tar.gz packages and optional coordinated Linux builds; public download links appear automatically when Linux assets are released.
- Local builds refresh an unpacked BitSkim installer drawer in the shared builds directory, with matching classic drawer/installer icons and archives kept in its packages subdirectory.
- Release automation enforces complete version notes, identical annotated tags and checked platform assets; publishes normal/latest repository releases; supports separate output directories, redacted logs and stable-name Aminet submissions from retained published archives.
- Android build/run/bootstrap commands keep downloaded tools, SDK/NDK, Gradle and custom OpenSSL builds in the external shared tools directory. Physical-device and cloud-provider validation remain pending.
- iOS selects regular files through copy-based Apple Files import, preserving provider originals.
- iOS Files-provider import guidance and explicit Save to Files for received files/folders, preserving originals and pausing incoming offers while browsing.
- Mac groups multi-interface devices into one card and menu entry, asks for the selected address, retains identity checks and uses iPhone/iPad device icons.
- iOS groups multi-interface discoveries into one computer with explicit, identity-checked address selection; boot migration messages are distinguished from successful app launches without resetting device data.
- Clearer verification results distinguishing successful readback, unconfirmed receiver verification and incomplete transfers.

### Bugs

- GitLab latest-release verification accepts only same-host, same-project read redirects; redirected writes remain refused.
- Fully verified existing files now advance folder recovery exactly once, including jobs containing only completed files.
- Corrected outdated batch-resume and website-launch wording in apps, guides and public website copy.
- Queued preconnection failures receive a fresh failed receipt, preserving history identity and allowing result notifications instead of reusing the previous successful transfer.
- Amiga LHA packaging normalizes level-0 path separators and header checksums for consistent nested extraction across LHa and OLHa readers.
- Mac disk images preserve the signed app metadata and validate the mounted/copied app; HFS hybrid metadata no longer invalidates the installed bundle signature.
- Full 0.2 releases require all intended Linux desktop/CLI archives for both architectures; missing packages are named and cannot silently reduce the publication inventory.
- Release inventory and iOS folder/background documentation now match the current application behavior.
- Mobile staging cleanup waits for the whole queue instead of deleting folder children after the first completed item; restored queues retain their owned roots.
- Android status reports bound queued path previews so large folder queues cannot overflow the display report.
- Aminet preparation honors the configured LHA extraction reader for archive verification.
- Avoid repeated empty-offer notifications while idle, keeping iOS settings responsive.
- iOS receiving addresses keep port numbers ungrouped in all locales; local launch supports Device Hub and older Simulator app names.
- Windows loads saved device identities at startup so remembered pairing survives restarting.
- Mac incoming approvals appear on the main window after dismissing Transfer tools or connection sheets.
- Windows installer blocks upgrades while either 0.1 or 0.2 is running.
- Windows Transfer tools follows the selected theme, retains report scroll position and selection during live updates, and avoids repainting unchanged labels.
- Windows receivers no longer ask for a second confirmation when destination free space is known to be sufficient; insufficient and unknown-space handling remains explicit.
- Windows startup and Transfer tools layout fitted to high-DPI desktop work areas; scaled controls and reachable footer actions.

## 0.1 — Initial release

- Direct file sharing between native macOS, Windows and AmigaOS clients, with experimental DOS, Atari TOS/MiNTNet, RISC OS and Windows Classic clients.
- Automatic discovery through local-network broadcasts and manual IPv4 connections.
- File and folder transfers, including nested and empty directories on capable clients.
- Incoming-transfer approval, destination selection, progress reporting and cancellation.
- Sequential transfer queues with pause-after-file, continue, retry, skip and clear controls.
- Rename, skip and replace conflict policies, destination filename adaptation and disk-space previews.
- Temporary receive files, CRC-32 integrity checks and negotiated written-file verification.
- TLS encryption, verification-code pairing and remembered device keys on modern macOS and Windows clients.
- Checked resume for retained interrupted single-file downloads on modern clients.
- Separate upload/download speed limits, local connection diagnostics and session transfer history.
- Shared color themes and preferences for identity, visibility, receiving and automatic acceptance.
- Mac menu-bar operation, Windows tray operation and Amiga Workbench iconification, with background transfers.
- Amiga preferences application, ARexx management/events and NovaDock integration.
- Native file-drop integration and file/folder selection where supported by the client.
- Platform installers and portable packages, plus coordinated build, signing, packaging and release-publication scripts.
