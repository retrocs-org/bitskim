# Physical mobile acceptance — 0.3

Status on 30 November 2026: **not run; no physical iOS or Android device is available**. Simulator/emulator, host engine and provider-style staging checks are separate evidence. They do not establish authenticated cloud-provider access, permission behaviour or physical background/lock behaviour. Mobile clients remain development/source-only.

## Prepare synthetic data

From the repository root:

```sh
python3 scripts/prepare-mobile-review.py build/mobile-device-review
# Optional longer interruption fixture, in a new directory:
python3 scripts/prepare-mobile-review.py build/mobile-device-review-large --large-mib 128
```

The command refuses an existing kit directory. It creates a `Payload` tree with an empty file, Unicode name, binary content, nested/empty directories and a larger deterministic transfer file. `manifest.json` records all lengths, SHA-256 hashes and directories. Keep the manifest outside the selected tree. Use only synthetic test data in test provider folders; do not use personal documents.

Copy `results-template.json` for each physical device/provider combination. Record hardware, OS, app version/build ID, provider app version, date and pass/fail evidence. Every case starts `not_run`; creating fixtures does not mark a test passed. A provider that is not installed/enabled is `not_available`, not `passed`.

## File providers and permissions

Use the standard Apple Files picker on iOS and Android's system document picker. Test local storage first, then each installed and enabled provider: iCloud Drive (iOS), Dropbox, OneDrive and any other supported document provider. Sign in yourself. BitSkim does not need provider tokens.

1. Select a local regular file and the complete folder. Review names, sizes and counts before sending. Confirm that cancelling review sends nothing.
2. Repeat from a downloaded provider file, then a cloud-only file that needs downloading. The UI must remain responsive; preparation must complete before Send becomes available. Folder support depends on the provider; an unsupported grant should give an actionable failure without a partial queue.
3. Test offline availability and a revoked/expired provider grant. Show an error, preserve the original and avoid silently sending incomplete content. Restore access and retry explicitly.
4. Export received content to a provider, cancel once and complete once. Confirm local content remains. A successful picker handoff does not prove remote cloud sync; check the provider's sync status separately.
5. On iOS, test Local Network denial, manual-IP failure messaging and later approval in system Settings. On Android, test the permissions actually requested by the installed build and provider grants; broad access to unrelated storage must not be required. Do not reset or erase user app data to force a permission prompt.

## Lifecycle and file safety

Use a desktop receiver with its normal explicit incoming approval. Slow the synthetic large-file transfer with BitSkim's speed cap if needed. Test background/foreground, lock/unlock and an OS-terminated app during preparation, sending and receiving. Keep foreground/background outcomes separate for each OS.

- Queued/staged work must survive as documented and reopen paused. It must not send automatically or claim delivery without a verified receipt.
- Approved partial receives may be retained for explicit resume; cancellation must not remove previously completed files. Review retained partials before removing them.
- Existing destination files must remain unchanged unless Replace was explicitly chosen. Repeated deliveries should use safe names under the default policy.
- Record errors, progress, cancellation and recovery results. Confirm provider originals still have the original bytes and names after every test.
- Verify returned copies after each successful round trip. Point `--verify` at the received `Payload` directory (or its safely renamed root):

```sh
python3 scripts/prepare-mobile-review.py build/mobile-device-review \
  --verify /path/to/received/Payload
```

The verifier checks the complete structure and every file length/hash. Record any extra metadata companion separately rather than silently ignoring unexpected files. For individual-file tests compare that file with its manifest entry.

No continuous background receiving or guaranteed completion while locked is promised. Keep BitSkim open for active transfers; recovery should be explicit after interruption. See [IOS.md](IOS.md), [ANDROID.md](ANDROID.md) and [TRANSFERS.md](TRANSFERS.md).
