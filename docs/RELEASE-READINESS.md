# BitSkim 0.3 release readiness

Version **0.3** release record, prepared 30 November 2026. The previous public release is **0.2**, published on 27 November 2026. Publication receipts and sealed artifact manifests are retained outside Git; see [ROADMAP-0.3.md](ROADMAP-0.3.md) for scope and remaining platform limits.

The existing compatibility inventory and dated native checks in [VALIDATION.md](VALIDATION.md) describe 0.2 or earlier builds. They remain historical evidence and must not be relabelled as 0.3 acceptance. Every final 0.3 candidate needs its own build/package checks and appropriate native review.

A full repository release currently requires 18 compiled packages and 18 matching checksum files. Mobile development clients and the classic Mac prototype remain source-only. Windows 3.x has passed the documented WfW 3.11 native checks; its versioned setup ZIP is included in the 0.3 inventory, with other Winsock stacks/hardware still unverified. Releases use the unprefixed version tag and normal/latest host settings.

The isolated native Windows 0.2-to-0.3 upgrade and retained-partial cleanup passed on 30 November 2026; see the dated evidence in VALIDATION.md. Review current Mac signatures/notarization and native Amiga archive compatibility. Preserve existing virtual-machine sessions, bridge settings, user profiles and received files. Keep unavailable physical-device or target-system checks visible rather than treating compilation as a runtime pass.

The future Aminet workflow follows [AMINET.md](AMINET.md). Do not replace the published 0.2 tag, packages or receipts. Finalize the changelog, release notes, manual build instructions and website source before the fresh release build, because all are fingerprinted inputs.

Current development checks include native Win16 core/platform cancellation, filename boundaries, low/full-disk handling and directed discovery through NAT. Native WfW 3.11/TCP-IP32 LAN broadcasts and transfers through the existing vmnet Wi-Fi bridge also pass; other stacks/hardware remain unverified. The classic PowerPC Mac prototype compiles; native Mac OS 8/9 TCP/driver/HFS testing is unavailable and remains an explicit gate. The versioned Windows 3.x setup ZIP is part of the coordinated 0.3 inventory. The classic Mac prototype remains excluded.
