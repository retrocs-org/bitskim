# BitSkim 0.3

Released 30 November 2026. Platform coverage and outstanding native checks are documented in [VALIDATION.md](VALIDATION.md).

Direct local-network file sharing between modern desktops and classic computers, with native clients and no account or central server.

## Features

New in 0.3: incoming collection destination previews, saved favorite endpoints, reviewed support reports, the native Windows 3.x installer, corrected final GitHub receipts, Amiga AmiNotis result notifications and a source-only classic PowerPC Mac prototype. See the complete version changelog below. Classic Mac native validation remains pending.

- Absolute negotiation and file-list deadlines stop partial-frame trickle attacks without shortening recipient approval or active transfer verification.
- Android provider staging preserves an available original file modification date, including files inside selected folders.
- macOS pairing keys use Keychain; modern Windows keys use user-scoped DPAPI. Legacy plaintext settings migrate only after verified storage, and storage errors fail closed.
- Stable typed error codes and an explicit written-file verification API; remote error wording cannot choose local recovery actions.
- Negotiated collection connections reuse the same socket for successive files, retain per-file readback verification, and fall back to separate connections for older clients.
- Explicit recovery of interrupted folders from a trusted encrypted peer: re-approve the manifest, verify completed files and partial prefixes, preserve mismatches and unlisted files, then receive remaining data.
- Experimental Windows 3.x development client with native Win16/Winsock 1.1 build and import checks. The separate classic Mac OS 8/9 MacTCP prototype compiles; native TCP/driver/HFS validation remains pending.
- Opt-in file modification-date preservation, negotiated per transfer with content-bound records, verified temporary-file restoration and explicit success/failure receipts; disabled and older peers retain the original transfer protocol.
- Contextual recovery guidance for transfer errors, safe current-transfer retry actions and connection/folder shortcuts while retaining raw diagnostic errors.
- One maintained compatibility record generates the README, validation summary and public support table, distinguishing completed checks from unverified platforms.
- Nearby discovery through UDP broadcasts, or manual IPv4 connections.
- Files and folder collections on capable clients, approval prompts, progress, cancellation, session queues/history and conflict choices.
- Written-file CRC32 verification and compatibility/discovery diagnostics.
- Mac, modern Windows and Linux prefer TLS, support verification-code pairing and remembered device identities. Retro connections use plaintext.
- Shared color palettes and native platform integration. Experimental iOS and Android clients are included as source only.

## Installation

Choose the package for your platform from the tagged release. macOS uses the signed/notarized Apple silicon DMG or ZIP; modern Windows uses its x64 setup or portable ZIP. Windows packages are unsigned. Unpack the Amiga archive and open Install; the Amiga requires AmigaOS 3.x and a compatible TCP/IP stack. DOS, Atari, RISC OS and Windows Classic packages have limited validation; consult their platform guides before installation.

Linux desktop+CLI tar.gz archives target arm64/x86-64 with distribution-provided GTK 4.12+, GLib/GIO and OpenSSL 3; see docs/LINUX.md for installation and limits.

Open BitSkim on both devices on a trusted local network, allow incoming connections and approve transfers on the receiving device. Individual files are limited to 2 GiB minus one byte. Opt-in retro metadata is preserved by supported clients. Mobile clients require development builds and are not public binary downloads. See docs/INSTALLATION.md, docs/BUILDING.md and docs/VALIDATION.md in the source for requirements and validation limits.

## Source and Licence

- Website: https://bitskim.retrocs.org
- Source: https://github.com/retrocs-org/bitskim
- Tagged release: https://github.com/retrocs-org/bitskim/releases/tag/0.3
- Licence: https://github.com/retrocs-org/bitskim/blob/0.3/LICENSE.md

BitSkim-owned code is MIT licensed. Third-party components retain their own terms. DOS binaries link GPL-licensed mTCP; RISC OS and Atari packages include their required corresponding-source/relink material and notices. See THIRD-PARTY-NOTICES.MD.

## Version Changelog

### 0.3

#### Features

- Added optional AmiNotis notifications to the Amiga client, with grouped transfer results, a persisted Notifications preference, nonblocking native service calls and graceful unavailable-service handling.
- Added read-only destination previews for incoming collections on macOS, Windows, Linux, iOS and Android, with mapped filenames, existing/skipped files, possible collisions and blocked limits before approval.
- Added persistent favorite clients on those clients, including manual IPv4 endpoints usable without discovery while retaining saved-ID and TLS checks.
- Added a compiled, source-only classic PowerPC Mac OS 8/9 single-file MacTCP prototype with exclusive receive staging and CRC32/readback checks; native validation remains pending.
- Added a native Windows 3.x installer with package verification, staged updates, Program Manager shortcuts and ownership-checked removal that preserves changed files and user data; its versioned ZIP/checksum is included in the coordinated 0.3 release.
- Added previewed support reports on macOS, Windows, Linux, iOS and Android with independent opt-ins for names, addresses and paths; credentials, trust codes, device IDs and raw errors are excluded.
- Added an isolated Windows for Workgroups 3.11/TCP-IP test environment with repeatable build/run commands, single-instance protection and optional NAT receive tests.
- Aminet preflight checks the published package version and obsolete filenames, with explicit replacement metadata for older archives.

#### Enhancements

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

#### Bugs

- Corrected stale documentation for file-date preservation, legacy-sender readback and RISC OS metadata, and separated implementation status from pending native acceptance.
- The isolated Windows installer review now derives its version labels from the actual baseline instead of hardcoding 0.1.
- GitHub publication receipts now use the verified final release URL rather than the original draft URL.
- Open Watcom function segmentation keeps the expanded shared core within 16-bit code-segment limits.
- Corrected Win16 control instance ownership and used a bounded native scrolling diagnostics view instead of relying on a multiline edit buffer in the constrained local heap.
- Fixed the Win16 linker preset overriding the stack to 8 KB and causing a native shutdown fault; the final NE image now requires a 32 KB stack and retains stack checks.
- Aminet generation and upload checks reject overlong short descriptions, invalid readme metadata, mismatched filenames and failed archive integrity before transferring files.
