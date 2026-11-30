# BitSkim 0.3 development status

Updated 30 November 2026. Release scope: **0.3**. Previous published application: **0.2**. Implementation and native acceptance are separate below; an implemented feature is not a claim that every target has passed runtime testing.

| Area | Implemented | Acceptance and limits |
| --- | --- | --- |
| Recovery | Interrupted-job view, verified/resumable work and explicit retry/restart actions. | Host recovery and file-safety regression coverage; final candidate native checks remain required. |
| Connections | Guided diagnostics, interface/address information and a connection test without sending files. | Native WfW 3.11 NAT and existing Wi-Fi bridge discovery/transfer checks pass; other stacks and hardware remain unverified. |
| Support reports | Local preview/export with optional names, addresses and paths; secret fields excluded. | Redaction fixtures pass. No automatic upload. |
| Destination preview | Read-only folder preflight, filename adaptation, collision/limit warnings and saved favorites. | Host tests cover stale approvals, links, Unicode collisions, damaged stores and identity mismatches. |
| Website | Client chooser, same-page searchable/collapsible Support, connection guide, download freshness, previous releases and checksum instructions. | Published-asset matching and cached/API-failure tests; local development version is never offered as a published download. |
| Windows 3.x | Genuine Win16 client and versioned installer ZIP in the coordinated build. | Native WfW 3.11 TCP/IP32 checks pass for discovery, bidirectional transfers, cancellation, low/full disk and filename limits. Other Winsock stacks/hardware remain unverified. |
| Classic Mac | PowerPC MacTCP single-file prototype and reproducible toolchain setup. | Compiles and has host parser tests. No native Mac OS 8/9 system is available; TCP/driver/HFS checks remain pending. Excluded from normal release inventory. |

## Remaining release gates

- Modern Windows review passed on 30 November 2026: isolated 0.2-to-0.3 upgrade, running-client refusal, user-data preservation, uninstall/reinstall and retained-partial cleanup. Recheck if the final candidate changes these paths.
- Extract a fresh 0.3 Amiga archive with installed native LHa and the exact OLHa 0.4.4 Amiga binary in the owner's existing Workbench session; compare every extracted file with the package manifest.
- Physical iOS/Android provider, background and permission checks remain pending: no physical device is available. Follow [MOBILE-DEVICE-REVIEW.md](MOBILE-DEVICE-REVIEW.md); simulator results do not certify cloud providers or physical lifecycle behaviour.
- Run fresh regression/build/package checks against the final source; sign/notarize the Mac candidate before publication and inspect its exact artifacts.
- Preserve published 0.2 tags, packages, receipts and dated compatibility evidence. Follow [AMINET.md](AMINET.md) for a future submission.

GitHub receipts now use the verified final published URL, and interoperability tests cover published 0.1 and 0.2 engines in both directions. These are completed implementation checks, not outstanding roadmap proposals.

Keep the classic-computer illustration, same-page Support and existing branding. Finalize changelogs, release notes and manual build instructions before the candidate build because they are fingerprinted inputs. Publication is a separate, explicitly requested release action.
