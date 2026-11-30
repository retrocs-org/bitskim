# Windows 3.x development client

The experimental client targets Windows 3.1/3.11 with an installed Winsock 1.1 TCP/IP stack. It is a real 16-bit NE executable, built for 8086 large model; it does not require Win32s. It has nearby discovery, manual IPv4, file selection, receive approval, queue/cancel, progress and diagnostics. It uses plaintext and ASCII DOS 8.3 filenames; long or unrepresentable paths are refused. Folder-batch approval, TLS, pairing and resume are not offered by this port.

Build on Apple silicon using the shared Open Watcom installation:

```sh
python3 scripts/build-windows16.py
```

Use `--watcom PATH` for another installed Open Watcom tree. The script compiles the current shared core and checks NE format and allowed Win16 imports. It writes `build/windows16/BITSKIM.EXE`. Copy it to an isolated test Windows directory; select a nearby client or enter its IPv4 address, then choose Send file. Incoming files require approval and an unused ASCII/8.3 destination.

## Native installation package

Build the Win16 client and its native setup package together:

```sh
python3 scripts/build-windows16-installer.py
```

The output is `outputs/BitSkim-0.3-Windows3x-Setup.zip` and its SHA256 sidecar. An unpacked copy is placed in `~/Development/builds/BitSkim/Windows3x/`. Extract the whole ZIP on the Windows machine, keeping `INSTALL.EXE` alongside its `FILES` directory. Run `INSTALL.EXE` from Program Manager's File / Run dialog, choose an absolute DOS 8.3 destination (normally `C:\BITSKIM`), then select **Install / Update**. Setup adds **BitSkim** and **Uninstall BitSkim** to a Program Manager group. No Win32s, system DLLs or network settings are installed.

For updates, close BitSkim and run the new extracted `INSTALL.EXE` against the existing destination. Setup checks the package, stages and reads back all files, then replaces only program files that still match its ownership manifest. A modified or unrecognized file stops the update; restore the matching original program file or choose another destination. Settings, received files and other unowned files are preserved. Do not remove `INSTALL.DAT` manually.

To uninstall, close BitSkim and open **Uninstall BitSkim**, or run the installed `SETUP.EXE /REMOVE`. After confirmation a small DOS helper finishes removing the unloaded setup program. Only unchanged owned files are removed; modified files and other data are kept. An empty Program Manager group may remain. The CRC ownership manifest detects accidental changes; it is not an authenticity signature.

Test the installer in the isolated local guest with:

```sh
python3 scripts/run-windows16.py --installer --build
```

This starts setup with `C:\BSKQA` as its proposed test destination. Omit `--build` to use the existing installer build, or add `--stage-only` to copy it without starting Windows. The single-instance guest lock also protects installer staging.

## Local Windows 3.11 test environment

DOSBox-X is provided by Homebrew (`brew install dosbox-x`). Open Watcom remains shared with the DOS client under `~/Development/tools/msdos/toolchain/open-watcom`; Windows/TCP-IP media and the installed guest stay outside the repository under `~/Development/tools/win311`.

The prepared environment uses a separate copy of the existing local Windows for Workgroups 3.11 installation with Microsoft TCP/IP-32. The original installation is unchanged. No Windows media is distributed with BitSkim. To prepare another environment from an installed drive containing `WINDOWS` and TCP/IP-32:

```sh
python3 scripts/bootstrap-win311.py --from-dir /path/to/installed-drive
python3 scripts/run-windows16.py --build
```

On this Mac the environment is already prepared; run the second command from the BitSkim project folder, or open `~/Development/tools/win311/Windows 3.11.app`. `--build` compiles the current source, stages the executable and starts Windows with BitSkim open. Omit it to stage the existing build. `--stage-only` stages without launching. Close the guest before staging a replacement: the launcher holds a single-instance lock to prevent two emulators writing the same guest.

The guest mounts only `win311/drive` as `C:` and `win311/share` as `D:`. `D:` contains `BITSKIM.EXE`, `EMPTY.TXT` and `BINARY.DAT`. Native incoming transfers still require approval and a save destination. Use **10.0.2.2** in the Windows client to reach a Mac client listening on port 46440. Normal runs use SLIRP NAT without an inbound mapping; LAN broadcast discovery cannot cross that NAT.

For an explicit host-to-guest receive test, close the normal guest and run:

```sh
python3 scripts/run-windows16.py --receive-test
```

This adds a temporary host TCP **46441** → guest TCP **46440** mapping while DOSBox-X is running. DOSBox-X binds this mapping on all host interfaces; normal launches do not enable it. A Mac test peer can connect to **127.0.0.1:46441**. No changes to the existing Amiga Wi-Fi Bridge or other guests are required.

A bounded local protocol peer supports the included fixtures:

```sh
# While the guest runs with --receive-test; approve the incoming offer in Windows.
python3 tests/win311_peer.py send --file EMPTY.TXT
python3 tests/win311_peer.py send --file BINARY.DAT

# Then send one of the D: fixtures from Windows to 10.0.2.2.
python3 tests/win311_peer.py receive
```

The host receiver binds only localhost. The peer refuses other fixture names/sizes, checks CRC32 and exact file contents, and writes evidence to `win311/logs/native-transfers.jsonl`. Received-file test fixtures are preserved; use a fresh test environment or another unused name when repeating receives. The guest uses ASCII DOS 8.3 names. For automation, send individual emulated keypresses slowly; fast host text injection can drop characters in this old guest.

Exit BitSkim with **Alt+F4**, then exit Windows from Program Manager. **Ctrl+F9** closes DOSBox-X. **Ctrl+F10** releases a captured mouse.

## Native validation status

On 29 November 2026, BitSkim **0.3** was run in Windows for Workgroups 3.11 under Homebrew DOSBox-X 2026.10.01 SDL2, with Microsoft TCP/IP-32 and NE2000 I/O 0x300 / IRQ5 using SLIRP. The review passed startup, manual-IP connections, bidirectional empty-file and 65,536-byte binary transfers, CRC32/exact-content checks, keyboard file selection and clean shutdown. The Windows receiver confirmed written-file verification. The simple host QA peer provides a legacy COMPLETE acknowledgement; outgoing UI correctly does not claim receiver disk verification from that peer.

Native testing found an 8 KB stack override in the Open Watcom Windows linker preset. The build now links after applying that preset, keeps compiler stack checks enabled, verifies a **32 KB** stack in the final NE header, and retains a linker map. Function segmentation (`-zm`) prevents the growing core from exceeding a single 64 KiB code segment. Diagnostics uses a bounded native scrolling snapshot with wrapped lines, Page Up/Down, Home/End and a scrollbar. It avoids the Win16 multiline edit control's local-heap limit. Child controls use the application instance and window callbacks retain explicit instance thunks.

Native setup installation, update, refusal to overwrite a modified program file, Program Manager shortcuts and uninstall passed in the isolated `C:\BSKQA` destination. Host-side checks confirmed the installed bytes match the package and unrelated test files survive update/removal.

Additional native core/platform acceptance passed directed UDP discovery through SLIRP forwarding, maximum 8.3 filenames, refusal of reserved/overlong/unrepresentable paths, active cancellation after data arrived, insufficient-space refusal, a real FAT-disk write failure after approval, cleanup and a successful transfer afterward. The disposable disk sentinel and unrelated files were preserved. These checks use a separate Win16 harness linked to the shipping core/platform; the earlier interactive review covers the client UI. On the same date, an additional opt-in run through the existing Apple vmnet/en0 bridge passed actual LAN broadcasts, automatic discovered-endpoint selection and bidirectional synthetic file transfers with exact disk-content checks. The 0.3 release inventory now includes the versioned setup ZIP; the public website only displays its download once that asset is published. Other Winsock stacks and physical hardware remain unverified. Host-side compile/import checks alone do not satisfy those gates.

## Repeat the isolated failure checks

Close the normal guest first. In two host terminals, run:

```sh
python3 scripts/prepare-win311-review.py --run
# Once the guest is starting, in the other terminal:
python3 tests/win311_review_peer.py
```

The preparation command builds the current client and a separate native QA program. It creates a fresh `Qxxxxxxx` directory under the guest share and a marked, disposable FAT floppy image under `win311/media`. Only that disk is filled for the low/full-disk tests. Native results and host results are retained under the new share directory and `build/windows16-review/`; normal profiles and user files are not involved. The isolated guest exits Windows after completing the sequence.

This explicit QA configuration temporarily forwards host TCP46441 and UDP46442 to guest port 46440. DOSBox-X binds those forwarding ports on all host interfaces. The normal guest configuration is unchanged and has no inbound mapping. Directed UDP proves native discovery parsing/catalogue handling; it does not certify bridged broadcasts. The peer checks bounded fixtures and written bytes independently, and checks for leftover partial files. A disk-write failure can close the connection without delivering an error frame; the native log must still confirm a storage failure.

## Opt-in Wi-Fi bridge

Normal launches still use NAT. To run this isolated guest on the existing shared Wi-Fi bridge:

```sh
python3 scripts/run-windows16.py --bridge en0
```

This reuses `~/Development/tools/msdos/bin/dosbox-x-vmnet` and the signed helper under `~/Development/tools/amiga/vmnet-helper-0.13.0`. It does not install a helper, change host permissions or alter existing Amiga/Windows sessions. File/printer sharing must already be disabled in the isolated guest; ambiguous/enabled settings are refused. The bridge MAC comes from vmnet and has a distinct interface identity for this guest. The launcher retains the single-guest lock and stops only its own emulator/helper when finished. `--bridge` and `--receive-test` cannot be combined.

Repeat the bounded native broadcast/transfer acceptance in two terminals:

```sh
python3 scripts/prepare-win311-review.py --bridge en0 --run
python3 tests/win311_lan_peer.py --interface en0
```

The host sends discovery broadcasts on the selected active LAN, accepts only the expected synthetic file, validates the native guest's actual broadcast, then sends a bounded reply into the fresh private QA directory. This LAN test does not mount or fill a floppy. It preserves normal NAT configuration and logs its own artifact hashes/results for review. Use the matching interface on both commands.

The coordinated 0.3 release build invokes the setup builder with `--no-stage`, supports its selected output directory, and verifies both the client fingerprint and the installer dependency before accepting the ZIP. The standard repository release includes the setup ZIP and its SHA-256 sidecar. Mobile clients and the untested classic Mac prototype remain outside that asset inventory.
