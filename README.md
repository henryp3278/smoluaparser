# smoluaparser

A very fast pure-Python user-agent parser for major platforms.
No dependencies, and `parse()` never raises for ordinary inputs of any type.

```python
from smoluaparser import parse

parse("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.6099.43 Mobile Safari/537.36")
# Result(os_name='Android', os_version='14', device_model='Pixel 8',
#        app_name='Chrome', app_version='120.0.6099.43')

parse("Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1")
# Result(os_name='iOS', os_version='17.2', device_model='iPhone',
#        app_name='Safari', app_version='17.2')

```

## Installation

```bash
pip install smoluaparser
```

Requires Python ≥ 3.10; no third-party dependencies. From a checkout:
`pip install .` — or vendor the `smoluaparser` package directory into your
project (`from smoluaparser import parse`).

## Output

`parse(ua)` returns an immutable `Result` named tuple — unpack it, index it,
or use the attributes:

| Field | Meaning | Examples |
|---|---|---|
| `os_name` | Operating system (`""` if unknown; a few legacy forms also parse) | `Windows`, `macOS`, `iOS`, `Android`, `Linux`, `ChromeOS` |
| `os_version` | OS version, `""` if the UA doesn't carry one (`""` for Linux/BSD; ChromeOS reports its build number) | `10` (Windows), `17.2` (iOS), `10.15.7` (macOS) |
| `device_model` | Device model, `""` on desktop and where the UA carries no model (e.g. Firefox Android, Chrome reduced UA) | `Pixel 8`, `SM-S918B`, `iPhone`, `iPad` |
| `app_name` | Browser or client app | `Chrome`, `Microsoft Edge`, `Safari`, `Firefox`, `curl` |
| `app_version` | Version of the above, `""` if unknown | `120.0.0.0`, `17.2` |

Aliases `parse_ua` / `parse_user_agent` point at the same function.
Input may be `str`, `bytes`, or anything else. `None`, empty input, wrong
types (`int`, `list`, `bytearray`, …), and malformed strings all yield a
`Result` instead of raising. Fields that cannot be determined are `""` —
partial results are common (e.g. an unrecognised browser on Windows still
reports the OS); the result is all-empty only when nothing is recognised.
`bytes` are decoded as UTF-8 with invalid sequences ignored. Note
`Result()` is all-empty but still truthy (it's a 5-tuple) — test fields,
not the result: `if result.app_name:`

### Conventions & limitations

- **Windows versions are mapped** from NT kernel numbers: `NT 10.0 → 10`,
  `6.4 → 10`, `6.3 → 8.1`, `6.2 → 8`, `6.1 → 7`, `6.0 → Vista`, `5.1/5.2 → XP`,
  `5.0 → 2000`, `4.0 → NT 4.0`. Unmapped NT numbers are returned as written;
  spelled-out forms (`Windows 2000`) are also accepted.
  Windows 11 also reports `NT 10.0` — indistinguishable in a UA string, so
  `10` is returned for both (Client Hints would be needed to separate them).
- macOS versions are returned as written (`_` → `.`); modern browsers
  commonly freeze this token at `10.15.7`, so it often isn't the true macOS
  version. (Non-numeric tokens like `Mach-O` yield `""`.) Client Hints
  (`Sec-CH-UA-*`) are the only way to get the real version.
- iPadOS in desktop mode sends a Macintosh UA and reports as macOS —
  indistinguishable from a Mac in the UA string.
- iOS browser UAs say only `iPhone`/`iPad`/`iPod`; when a UA does carry a
  specific hardware id (e.g. `iPhone15,3` in some app UAs) it is returned
  as-is.
- Android model codes are returned as in the UA (`SM-S918B`), with
  ` Build/…` suffixes stripped. Emulator identifiers become `Android Emulator`.
  Chrome's reduced UA also freezes the version at `Android 10` with
  placeholder model `K`, which returns `""`.
- There is no bot detection: parser output describes what the UA claims —
  a bot presenting a browser UA is reported as that browser/OS, and a plain
  bot token becomes `app_name`.
- Some app UAs with nested parentheses report only the app reliably
  (OS/device fields may be meaningless guesses for those shapes).
- **Family-name spellings follow `uap-core` conventions** for the families
  above (`Mobile Safari → Safari`, `Mac OS X → macOS`, `Chrome OS → ChromeOS`,
  `Edge → Microsoft Edge`, `SamsungBrowser → Samsung Internet`, Windows
  NT→marketing mapping as above). Versions are single strings (not
  uap-core major/minor/patch); deliberate deviations: full app-version
  tokens are kept (4-part Chrome versions), Android devices are the literal
  UA model code rather than a marketing name, and unknown fields are `""`
  not `Other`.

## Why it's fast

- **No regexes.** Browser UAs are `Mozilla/5.0 (<platform>) …`; the platform
  segment — which determines OS and device — is located with two C-speed
  `str.find` calls and dispatched on its first characters. Browser/app
  versions are located with C-speed substring searches (`Chrome/`, `Edg/`,
  `CriOS/`, …) in specificity order, with the plain-Chrome hot path gated
  by a single suffix check.
- **Memoised.** Results are cached in a bounded dict (8,192 entries, UAs up
  to ~4 KiB, cleared wholesale when full). Real traffic repeats UA
  strings constantly, so repeat parses are a single dict lookup. Not an LRU
  and no TTL: when full the whole cache is dropped (expect a brief hit-rate
  dip). Only `str` keys ≤~4 KiB are stored (`bytes` are cached after
  decoding); longer UAs are parsed on every call. The cache is per-process.

Measured on Python 3.14 (see `benchmarks/bench.py`):

- **~30–32 million parses/sec cached** — `parse()` on 10 repeated UAs (same
  string objects, best-of-3, GC off), so a dict hit plus call/loop overhead.
  For scale only (~24×) against the uncached minimal regex baseline below,
  which does less work and runs on a different corpus (see bench footnotes).
- **~2.1 million parses/sec uncached compute** (internal `_parse_uncached`
  on a fixed mixed desktop/Android/iOS snapshot corpus, best-of-2, GC off)
  and **~1.4M/sec for `parse()` on brand-new strings** (includes hashing
  and cache insertion). Against the minimal baseline the uncached ratio is
  ~1.5× — faster even before caching, while doing more (Edge/Opera/Samsung
  wrapper detection, device-model cleaning, app token parsing). Indicative
  only (developer machine, Python 3.14); run `benchmarks/bench.py` on your
  hardware.

```bash
python3 benchmarks/bench.py
```

## Supported (major only)

- **OS:** Windows, macOS, iOS (incl. iPod), Android, Linux, ChromeOS.
  `X11; <token>` returns the token as `os_name` (typically a BSD). A few
  legacy forms also parse (Windows Phone, spelled-out Windows versions).
- **Browsers:** Chrome, Microsoft Edge, Firefox, Safari, Opera,
  Samsung Internet. Chromium forks (e.g. Brave, Vivaldi) presenting a
  `Chrome/` token report as Chrome unless they present a recognised
  wrapper token; Android WebViews and in-app browsers likewise report as
  Chrome. IE11 (Trident/7) UAs parse the OS but `app_name` is `""`.
- **Apps:** for non-Mozilla UAs the leading token is returned verbatim as
  `app_name` (e.g. `curl/…`; `okhttp` is reported as `OkHttp`), with
  OS/device taken from the parenthesised segment when present. No app
  allow-list is applied.

## Operations

- **Thread safety:** `parse()`, `clear_cache()`, and `cache_size()` may be
  called concurrently from multiple threads; results are always correct.
  Caveats: under concurrency the 8,192 bound is approximate (inserts
  already past the length check can overshoot it by a few entries before
  the next insert clears), and concurrent misses on the same UA may compute
  it twice (identical results; object identity is not guaranteed). No locks
  are held, so the parser adds no fork hazards of its own — still prefer
  forking before starting threads (or `forkserver`/`spawn`), per CPython's
  own multi-threaded-fork warning. On free-threaded builds
  (3.13t/3.14t) the same reasoning applies — every cache operation is a
  single atomic dict operation and the cache is never iterated. The cache
  is per-process (forked workers inherit a copy-on-write copy).
- **Input size & memory:** `parse()` scans the whole string — there is no
  internal truncation. Cache admission is byte-bounded (~4 KiB via
  `sys.getsizeof`); longer UAs are parsed correctly but never cached, and
  fields from them are retained only in the `Result` you hold. Memory is
  roughly `entries × (UA size + retained field sizes + ~200 B)`: typical
  UAs (~110 chars) cost ≈330 B/entry, ≈2.7 MB at the cap (measured). The
  adversarial bound (4 KiB UAs whose device/version tokens duplicate most
  of the string into the `Result`) is tens of MB — bound inbound UA length
  at your edge if that matters. Repeated drops of `cache_size()` from
  ≈8,192 toward 0 indicate wholesale clears (working set >8,192 distinct
  UAs); a size merely pinned at 8,192 is ambiguous — corroborate with
  latency.
- **Servers:** `parse(request.headers.get("User-Agent"))` is safe even when
  the header is missing (`None` → all-empty `Result`). Duplicate headers
  are stack-dependent (`http.server`'s `headers.get()` returns the first,
  `dict(asgi_headers)` keeps the last). Header bytes are latin-1 by spec;
  `parse()` decodes `bytes` as UTF-8/ignore, which only affects non-ASCII
  free text (e.g. device model), never OS/browser detection.
- **Logging/JSON:** `Result` is a tuple — `json.dumps(result)` produces a
  JSON array; for an object use `json.dumps(result._asdict())`. Access
  fields as attributes or via `_asdict()`, not `result["os_name"]`, and
  pass the UA as a logging argument (`logger.info("ua=%s", ua)`), never as
  the format string.
- **`clear_cache()` / `cache_size()`:** in normal use you never need
  `clear_cache()` — entries are keyed by the exact UA string, so results
  cannot go stale (there is no TTL). Use it in tests for isolation, and
  `cache_size()` for observability (a plateau at 8,192 indicates churn).
  Both are safe to call any time.
- **WSGI sketch:**

  ```python
  from smoluaparser import parse

  def ua_middleware(app):
      def middleware(environ, start_response):
          environ["smoluaparser.result"] = parse(environ.get("HTTP_USER_AGENT", ""))
          return app(environ, start_response)
      return middleware
  ```

## Compatibility

Stable in 1.x: `parse` (including the `ua` parameter name), the five
`Result` fields (names, order, defaults), `clear_cache`, `cache_size`,
the `parse_ua`/`parse_user_agent` aliases, `Result.os/.device/.app/.browser`,
and `__version__`. Minor releases may recognise additional browsers/apps/OS
names — treat all string fields as open vocabularies. Cache internals and
any `_`-prefixed name (including `_parse_uncached`, used only by the
benchmark) may change at any time. Raising the Python floor is a breaking
change and will be noted in `CHANGELOG.md`.

## Tests

From a source checkout:

```bash
python3 -m unittest discover -s tests -v
```

No third-party dependencies; Python ≥ 3.10.

## License

MIT — see `LICENSE`.
