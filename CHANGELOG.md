# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

- `parse(ua, *, force=False)`: UAs longer than 512 characters now return an
  all-empty `Result` by default (real UAs are almost always <300 chars);
  pass `force=True` to parse them anyway.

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
