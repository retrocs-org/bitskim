# Website changelog

Changes to the BitSkim public website. Application changes are recorded in the
[app changelog](../CHANGELOG.MD). Website entries follow the corresponding app
version; release dates describe bundled website source, while deployment is tracked separately.

## Unreleased

### Enhancements

- Restored separate client download cards as the primary download view, removed the operating-system/processor chooser, and kept automatic GitHub asset/checksum links. Release details now follow the cards, with Linux grouped under Available clients.

## 0.3 — 2026-11-30

### Enhancements

- Clarified implemented but unreleased 0.3 work and native port limits; mobile folder guidance no longer presents an old development version as current.

- Added published-asset matching and client selection for the Windows 3.x setup ZIP; no download is invented before publication.
- Added an accessible same-page connection guide tailored to the sending and receiving clients, covering encryption, NAT/discovery, mobile providers, filename limits and prototype restrictions.
- Updated classic PowerPC Mac development status to the compiled MacTCP prototype while keeping its native-validation limit and unreleased status explicit.
- Prepared the next website development cycle while keeping public download labels tied to published releases and the released 0.2 fallback identity.
- Added a client chooser that filters validated published assets by operating system and processor, with manual client selection retained.
- Added searchable same-page FAQ answers and short setup/troubleshooting guides using existing native client screenshots.
- Added successful-fetch timestamps, cached-data failure notices, stable release history, checksum instructions and a separate upcoming 0.3 roadmap. Failed refreshes preserve the actual last-success timestamp.

## 0.2 — 2026-11-27 (bundled source)

### Features

- Collapsible client compatibility table in Support, showing completed checks and remaining validation limits for each platform.
- Compatibility information generated from the same maintained record as the app README and validation documentation.
- Support guidance for optional file modification-date preservation and mobile folder transfers.

### Enhancements

- Documented build fingerprints, recovery counters and confirmed checkpoint cleanup alongside the app guides.
- Updated version/metadata/recovery guidance without hardcoding the current public release; download cards continue using published GitHub release assets.
- Build/compatibility documentation now distinguishes the Windows 3.x development executable from classic Mac OS 8/9 port preparation; neither is presented as a released download.
- Automatic download matching for Linux desktop and CLI packages when they appear in public GitHub releases.
- Build and support documentation expanded for Linux and the experimental iOS and Android clients.
- Separate website changelog, linked from the website README.

## 0.1 — Initial website

### Features

- Single-page introduction with classic-computer illustrations, animated file transfers and actual application screenshots.
- Client downloads grouped by availability and experimental status, with unreleased clients collapsed.
- Automatic per-client GitHub release downloads, version labels, checksum links and shared source-archive links.
- Build-from-source instructions with platform requirements and manual compilation commands.
- Support section with collapsible frequently asked questions, including broadcast discovery, network troubleshooting and encryption.
- Application release-notes page and shared PHP header, footer and site configuration.

### Enhancements

- Server-side release metadata caching, last-known download information and clearly labelled fallback links when GitHub is unavailable.
- Public website and repository links standardized to bitskim.retrocs.org and retrocs-org/bitskim.

### Bugs

- Download links point to real GitHub release assets instead of local placeholder pages.
- Support aligns with the other page sections, and Build from source appears in the navigation.
