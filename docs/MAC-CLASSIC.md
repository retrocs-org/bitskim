# Classic PowerPC Mac OS 8/9 prototype

BitSkim 0.3 includes a compiled, source-only PowerPC prototype. **Native runtime validation is pending:** no Mac OS 8/9 system is available for acceptance testing. The prototype is kept outside the normal release inventory and is not advertised as a released download.

## Build manually

Install ordinary host dependencies through Homebrew, then build the pinned compiler and the application:

```sh
brew install boost cmake gmp mpfr libmpc bison texinfo flex
python3 scripts/bootstrap-classic-mac.py
python3 scripts/check-classic-mac.py
python3 scripts/build-classic-mac.py
```

Run commands from the project root. Shared compiler sources, generated interfaces and custom tools live under `~/Development/tools/classic-mac`; the bootstrap accepts `--directory`, the checker `--toolchain`/`--interfaces`, and the builder `--tools`/`--interfaces` for alternate locations. Retro68 is pinned to revision `a4a389c41e90b1095a40ccf13f28678b6cfbba86`, with its submodules. The builder generates the open-source Multiversal MacTCP declarations; no proprietary Apple SDK is downloaded or required. Their generated `Multiverse.h` contains the MacTCP parameter blocks.

The checker compiles PowerPC declarations and parameter-block size/offset assertions. The builder creates a real PEF application, resource-fork-preserving MacBinary and disk image under `build/mac-classic/`. It packages `BitSkim-0.3-MacOS8-9-PowerPC-Prototype.zip` with a checksum, manifest, notices and toolchain runtime license, and mirrors it to `~/Development/builds/BitSkim/MacClassic/`. A successful cross-build does not establish driver or filesystem compatibility.

## Running on a classic Mac

Use PowerPC Mac OS 8/9 with a MacTCP-compatible TCP/IP stack, including its compatibility driver. Decode `BitSkimClassic.bin` with a MacBinary-aware tool to retain the application's resource fork, or mount `BitSkimClassic.dsk`. Ordinary copying of a bare PEF is not an installation method.

Open BitSkim. Enter the receiver's decimal IPv4 address and choose **Send file**, or choose **Receive file** to listen on TCP port 46440. Choose an unused destination name to approve receiving. Cancel or Command-period stops a pending operation. The cooperative event loop continues processing events during network operations.

This first prototype supports one ASCII-named data-fork file at a time, with at most 31 filename bytes and 2 GiB minus one byte. It has no discovery, folders, TLS, pairing, resumable transfers or Finder metadata preservation. Resource-fork source files and aliases are refused. Encode classic Mac applications/documents in MacBinary or a suitable archive before transferring them. Use a trusted local network; a modern peer must allow plaintext, for example with Prefer encryption rather than Require encryption.

Receiving uses exclusive temporary-file creation, CRC32 and written-data readback, catalogue identity checks and a non-replacing HFS rename. Existing destinations are preserved. Cleanup only attempts to remove the temporary file it owns; changed or unrecognized files are kept. A legacy completion acknowledgement received by a sender does not prove receiver readback.

## Outstanding native acceptance

- Driver ABI, active/passive TCP, fragmented reads, empty/binary transfers and interoperability with modern clients.
- Cancellation and driver-request cleanup, timeouts, disk-full behavior, and failed final flushes.
- HFS catalogue/file-ID checks, aliases, existing names, 31-byte limits, resource forks and unexpected destination changes.
- Native dialog layout, keyboard access and clean exit on representative Mac OS 8/9 systems.

Host tests exercise the actual bounded wire parser, unsafe names, sizes and CRC vectors. They do not substitute for these native checks. A 68K Mac OS build is a separate future target.

References: [Retro68](https://github.com/autc04/Retro68), [Multiversal Interfaces](https://github.com/autc04/multiversal).
