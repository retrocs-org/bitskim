# Aminet submission policy

Apply this to every future BitSkim Aminet upload, including standalone and retained-release submissions. Reviewed on 28 November 2026 against the official [upload instructions](http://wiki.aminet.net/Uploading_instructions) and [readme specification](https://wiki.aminet.net/The_Readme_file). Recheck both pages before publishing; this document cannot anticipate later rule changes.

## Automated checks

- Upload only `bitskim.lha` and `bitskim.readme`, with identical base-name spelling and case. Names use letters, digits, dots, underscores or hyphens and stay within 30 characters. Version numbers belong in metadata, while repository packages retain their versioned names.
- Put `Short:` first. Its description is at most 40 characters and describes the purpose without repeating BitSkim, a version or a platform. Use restrained English wording; identify another required language if that ever changes.
- Require `Short`, `Uploader`, `Type` and `Architecture`, plus a matching `Version` for BitSkim updates. Reject duplicate or wrapped header fields, missing descriptions, controls, non-ASCII text and CRLF. The project uses 76-column lines, within Aminet's 78-character maximum, and a blank line before the description.
- Match the plain uploader contact, `comm/tcp` category and version to the submission. Describe the compiled Amiga binary as `m68k-amigaos >= 3.0.0`; do not list emulation-compatible platforms as additional compiled targets. An optional `Distribution` accepts only `Aminet` or `NoCD`.
- Test the actual archive with Unix LHa before opening FTP. Fresh preparations also compare extracted contents against the fixed Amiga payload manifest. Retained-release uploads must match the original published LHA hash.
- Read the published directory and previous readmes before transferring. Refuse the same version, missing prior version information, unreadable history, or detected older versioned packages without explicit replacement metadata. Include clearly identified changes for the new version; BitSkim's readme retains the complete historical changelog.
- Report updates made less than a week after the previous archive timestamp. Aminet recommends roughly weekly updates; this is guidance rather than an absolute ban on urgent corrections. Review the interval manually if a server timestamp is unavailable.
- Connect anonymously to `main.aminet.net`, enter `/new`, and use the configured email as the FTP password. Send archive and readme as binary data, in that order. Refuse incoming filename conflicts and preserve partial-upload receipts. No FTP deletion or automatic retry is performed.

## Replacing older filenames

Ordinary updates keep `bitskim.lha`; they do not need `Replaces:` for that same name. Review the project's existing Aminet entries for obsolete variants. When a differently named older archive must be removed, name it explicitly in external release settings:

```json
"aminet_replaces": ["comm/tcp/BitSkim-0.1.lha"]
```

Only use names actually present and belonging to this project. The generated readme requests their replacement by Aminet moderators. The tool accepts exact paths rather than Aminet's permitted wildcards, to avoid accidentally removing unrelated packages. Separate source/tool archives are not automatically treated as obsolete application versions.

The standalone preparation accepts the equivalent repeated option:

```sh
python3 scripts/aminet_release.py prepare \
  --uploader "you@example.org" --author "Your ASCII Name" \
  --replaces "comm/tcp/BitSkim-0.1.lha"
```

## Build, prepare and upload

The next development version is **0.3**. Version 0.2 is already published on Aminet; a future 0.3 submission must contain the reviewed new-version changes. Do not alter a published archive, tag or receipt to bypass the version check.

The standalone workflow remains:

```sh
./scripts/release-amiga.sh
python3 scripts/aminet_release.py prepare \
  --uploader "you@example.org" --author "Your ASCII Name"
python3 scripts/aminet_release.py check
# After reviewing the prepared files and the content conditions below:
python3 scripts/aminet_release.py upload --confirm-upload
```

The build creates a versioned local archive and a non-submittable readme template. Preparation copies the verified LHA to the stable Aminet name and records metadata/hashes in `outputs/aminet/submission.json`; that manifest is local, never uploaded. Correct generator inputs and prepare again rather than editing sealed files by hand. `check` is offline; upload/preflight additionally inspect the live published and incoming directories.

For coordinated GitLab/GitHub/Aminet publication or an already-published retained archive, follow [RELEASING.md](RELEASING.md). No ordinary build or preparation publishes anything. Contact details are public submission metadata and stay in external settings/generated outputs.

An upload receipt records progress and the previous published version/date. A transfer acknowledgement means awaiting moderator review. Preserve uncertain/partial receipts and inspect remote state before recovery; do not automatically resend or delete receipts to force another attempt.

## Content review before publication

Automation validates packaging and metadata; it cannot establish ownership or judge every image, text or licence. The release owner must review these conditions:

- Distribute only material whose terms permit Aminet redistribution. Exclude unlicensed commercial software and incompatible licences.
- Verify rights for third-party artwork, music, recordings and other media. Copyrighted samples from broadcasts/discs, protected-song covers and copied images or animations need the necessary permission; identifiable people must consent to distribution. Exclude sexual, insulting or obscene material.
- Include sources or a written offer when distributing GNU software as Aminet requires. Keep applicable dependency notices and source/relink materials; inspect each package's actual contents rather than assuming another client's licence applies.
- Do not include copied Workbench, system Installer, ROM or other operating-system material. BitSkim's own launcher/script and licensed icons are distinct from the external system Installer it requires.
- Never submit DMS disk images. BitSkim uses LHA; if a future distribution needs a disk image or another format, check the official accepted-format list first.
- Explain shareware, demo, usage or language restrictions in the readme if any are introduced. The present BitSkim application is freely distributed and uses English documentation.

Retain licence/provenance evidence in the source tree. Review new dependencies and payload-manifest additions before a release. Neither successful tests nor an upload receipt substitutes for this content review or moderator acceptance.
