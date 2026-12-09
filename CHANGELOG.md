# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

## [1.0.1] - 2026-12-09

### Changed

- Performance rewrite of the Mozilla hot paths (inlined dispatch,
  suffix-slice Chrome/Safari fast paths, Android sole-segment handling):
  ~2.1M uncached parses/sec on a mixed corpus, ~32M/sec cached.

### Fixed

- Unknown `A…` platforms (e.g. AIX) no longer reported as Android.
- `MacOS X …` platform segments now parse as macOS.
- iOS version no longer returns `"X"` from `like Mac OS X` when no OS
  version is present.
- Generic app parser no longer takes a version from inside parentheses.
- Windows Phone `OS 7.5` versions strip the `OS ` prefix; a bare
  `(Windows Phone; U)` segment yields an empty version.
- Failed parses are no longer cached as empty results.

## [1.0.0] - 2026-12-09

Initial release.

- `parse(ua) -> Result(os_name, os_version, device_model, app_name, app_version)`
  for major platforms: Windows, macOS, iOS, Android, Linux, ChromeOS.
- Major browsers: Chrome, Microsoft Edge, Firefox, Safari, Opera,
  Samsung Internet. Standalone app UAs identified by leading token
  (leading-token app and CLI UAs).
- No-regex hot path (C-speed substring dispatch on the platform segment)
  with a bounded memoisation cache (8,192 entries, UAs up to ~4 KiB).
- `parse()` never raises for ordinary inputs: any input type or malformed
  string yields a `Result` with undetermined fields as `""`.
- Requires Python ≥ 3.10. No third-party dependencies.
