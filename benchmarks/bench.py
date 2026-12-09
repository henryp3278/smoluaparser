#!/usr/bin/env python3
"""Benchmarks for smoluaparser (stdlib only, no new dependencies).

Run from the project root (also works from any cwd)::

    python3 benchmarks/bench.py

Measures, on this machine and interpreter:

1. Cached throughput -- ``parse()`` repeated on 10 realistic UAs, so every
   call after warm-up is a dict hit in smoluaparser's bounded cache.
2. Uncached throughput -- (a) ``parse()`` on many *fresh, unique* UA strings:
   each string object is parsed exactly once (so its hash is computed on
   insert, inside the timed region, as it would be for a newly arrived UA),
   and the cache is cleared between 5,000-string rounds so the 8,192-entry
   cache cap / wholesale clear never fires mid-round and no hits can occur;
   (b) the raw ``smoluaparser._parse_uncached`` bypassing the cache entirely,
   looped over a fixed snapshot corpus.
   Reported per category (desktop Chrome, Android Chrome, iOS Safari) and
   for an interleaved mixed corpus.
3. A naive regex baseline (``naive_regex_parse`` below): a handful of
   precompiled ``re`` patterns tried in order with early exit, returning a
   plain tuple.  It intentionally does *less* work than smoluaparser (no
   Edge/Opera/Samsung wrappers, no device cleaning, no app UAs),
   so it is a lower bound on what a regex parser costs, not a strawman:
   patterns are precompiled and it stops at the first platform/app match.

Timings use ``time.perf_counter`` with GC disabled during each timed loop,
repeat counts sized for roughly 0.3-1 s per measurement, and best-of-N
trials for the snapshot benchmarks to reduce noise.  Tune the ``_*``
constants below if you want longer/shorter runs.
"""

import gc
import re
import sys
import time
from pathlib import Path

# Allow ``python3 benchmarks/bench.py`` from the project root (the script's
# own directory, not the root, is what Python puts on sys.path).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smoluaparser import clear_cache, parse  # noqa: E402

try:
    from smoluaparser import _parse_uncached  # noqa: E402
except ImportError:  # pragma: no cover - private name moved/renamed
    _parse_uncached = None  # type: ignore[assignment]

# --------------------------------------------------------------------------
# Corpus: 10 realistic UAs for the cached benchmark.
# --------------------------------------------------------------------------

SAMPLE_UAS = [
    ("Windows Chrome",
     "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    ("Windows Chrome (newer)",
     "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/121.0.6167.85 Safari/537.36"),
    ("macOS Chrome",
     "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/120.0.6099.109 Safari/537.36"),
    ("macOS Safari",
     "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
     "(KHTML, like Gecko) Version/17.2 Safari/605.1.15"),
    ("iPhone Safari",
     "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
     "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 "
     "Mobile/15E148 Safari/604.1"),
    ("iPhone Chrome (CriOS)",
     "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
     "AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.6099.119 "
     "Mobile/15E148 Safari/604.1"),
    ("Android Chrome (Pixel 8)",
     "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/120.0.6099.43 Mobile Safari/537.36"),
    ("Android Chrome (Samsung)",
     "Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/119.0.6045.193 Mobile Safari/537.36"),
    ("Windows Firefox",
     "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) "
     "Gecko/20100101 Firefox/121.0"),
    ("Linux Firefox",
     "Mozilla/5.0 (X11; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0"),
]
SAMPLE_STRINGS = [ua for _label, ua in SAMPLE_UAS]

# --------------------------------------------------------------------------
# Unique-string generators.  Every generated string embeds its index ``i``
# in a version/build token, so strings are distinct by construction (the
# corpora builders/sanity checks also verify uniqueness of each pool).
# --------------------------------------------------------------------------

_DESKTOP_PLATFORMS = (
    "Windows NT 10.0; Win64; x64",
    "Macintosh; Intel Mac OS X 10_15_7",
    "X11; Linux x86_64",
)
_ANDROID_MODELS = (
    "Pixel 8", "Pixel 8 Pro", "Pixel 7 Pro",
    "SM-S928B", "SM-S918B", "2211133C",
)


def gen_desktop_chrome(i: int) -> str:
    major = 118 + (i // 997) % 22
    build = 6000 + (i % 997)
    platform = _DESKTOP_PLATFORMS[i % len(_DESKTOP_PLATFORMS)]
    return (
        f"Mozilla/5.0 ({platform}) AppleWebKit/537.36 "
        f"(KHTML, like Gecko) Chrome/{major}.0.{build}.{i} Safari/537.36"
    )


def gen_android_chrome(i: int) -> str:
    major = 118 + (i // 997) % 22
    build = 6000 + (i % 997)
    android_ver = 11 + (i // 997) % 5
    model = _ANDROID_MODELS[i % len(_ANDROID_MODELS)]
    return (
        f"Mozilla/5.0 (Linux; Android {android_ver}; {model} "
        f"Build/UP1A.{i:06d}) AppleWebKit/537.36 (KHTML, like Gecko) "
        f"Chrome/{major}.0.{build}.{i} Mobile Safari/537.36"
    )


def gen_ios_safari(i: int) -> str:
    major = 16 + (i // 997) % 3
    minor = (i // 101) % 10
    if i % 4 == 3:
        platform = f"iPad; CPU OS {major}_{minor} like Mac OS X"
    else:
        platform = f"iPhone; CPU iPhone OS {major}_{minor} like Mac OS X"
    return (
        f"Mozilla/5.0 ({platform}) AppleWebKit/605.1.15 "
        f"(KHTML, like Gecko) Version/{major}.{minor}.{i} "
        f"Mobile/15E148 Safari/604.1"
    )


def gen_mixed(i: int) -> str:
    """Interleave the three categories round-robin."""
    return _GENERATORS[i % 3](i // 3)


_GENERATORS = (gen_desktop_chrome, gen_android_chrome, gen_ios_safari)
_CATEGORIES = (
    ("Desktop Chrome", gen_desktop_chrome),
    ("Android Chrome", gen_android_chrome),
    ("iOS Safari", gen_ios_safari),
)

# --------------------------------------------------------------------------
# Naive regex baseline: a few precompiled patterns, tried in order with
# early exit.  Platform order: Android, iOS, Windows, macOS (disclosed --
# ordering favours Android/iOS slightly).  Returns a plain tuple.
# --------------------------------------------------------------------------

_RE_ANDROID = re.compile(r"Android\s+([\d.]+)(?:;\s*([^;)]+))?")
_RE_IOS = re.compile(r"\((iPhone|iPad|iPod);.*?OS\s+([\d_]+)")
_RE_WINDOWS = re.compile(r"Windows NT\s+([\d.]+)")
_RE_MAC = re.compile(r"Mac OS X\s+([\d_]+)")
_RE_CHROME = re.compile(r"(?:Chrome|CriOS)/([\d.]+)")
_RE_FIREFOX = re.compile(r"Firefox/([\d.]+)")
_RE_SAFARI = re.compile(r"Version/([\d.]+)")


def naive_regex_parse(ua: str) -> tuple:
    """Deliberately simple regex parser -> (os, os_ver, device, app, app_ver)."""
    os_name = os_ver = device = app_name = app_ver = ""
    m = _RE_ANDROID.search(ua)
    if m:
        os_name, os_ver = "Android", m.group(1)
        device = (m.group(2) or "").strip()  # may keep a " Build/..." tail
    else:
        m = _RE_IOS.search(ua)
        if m:
            device, os_name = m.group(1), "iOS"
            os_ver = m.group(2).replace("_", ".")
        else:
            m = _RE_WINDOWS.search(ua)
            if m:
                os_name, os_ver = "Windows", m.group(1)
            else:
                m = _RE_MAC.search(ua)
                if m:
                    os_name = "macOS"
                    os_ver = m.group(1).replace("_", ".")

    m = _RE_CHROME.search(ua)
    if m:
        app_name, app_ver = "Chrome", m.group(1)
    else:
        m = _RE_FIREFOX.search(ua)
        if m:
            app_name, app_ver = "Firefox", m.group(1)
        else:
            m = _RE_SAFARI.search(ua)
            if m:
                app_name, app_ver = "Safari", m.group(1)
    return (os_name, os_ver, device, app_name, app_ver)


# --------------------------------------------------------------------------
# Timing helpers.
# --------------------------------------------------------------------------

def _time_loop(func, corpus, repeats):
    """Time ``repeats`` passes over ``corpus`` calling ``func(ua)``."""
    gc.disable()
    try:
        start = time.perf_counter()
        for _ in range(repeats):
            for ua in corpus:
                func(ua)
        return time.perf_counter() - start, repeats * len(corpus)
    finally:
        gc.enable()


def _best_of(func, corpus, repeats, trials):
    best_elapsed = float("inf")
    total = 0
    for _ in range(trials):
        elapsed, total = _time_loop(func, corpus, repeats)
        best_elapsed = min(best_elapsed, elapsed)
    return best_elapsed, total


def _time_empty_loop(corpus, repeats):
    gc.disable()
    try:
        start = time.perf_counter()
        for _ in range(repeats):
            for ua in corpus:
                pass
        return time.perf_counter() - start, repeats * len(corpus)
    finally:
        gc.enable()


def _time_parse_unique(gen, total_target, round_size, start_index):
    """Time parse() over fresh unique strings, each used exactly once.

    Strings are generated *outside* the timed region (one round at a time,
    then discarded), the cache is cleared between rounds, and timed rounds
    (5,000 entries) stay well under smoluaparser's 8,192-entry cap, so no
    hits and no wholesale cache clears occur while timing.
    """
    parse_local = parse
    total = 0
    elapsed = 0.0
    index = start_index
    checked = False
    while total < total_target:
        corpus = [gen(i) for i in range(index, index + round_size)]
        index += round_size
        if not checked:
            if len(set(corpus)) != len(corpus):
                raise RuntimeError("generator produced duplicate UA strings")
            checked = True
        clear_cache()
        gc.disable()
        try:
            start = time.perf_counter()
            for ua in corpus:
                parse_local(ua)
            elapsed += time.perf_counter() - start
        finally:
            gc.enable()
        total += len(corpus)
    return elapsed, total


def _make_corpus(gen, count, start=0):
    corpus = [gen(i) for i in range(start, start + count)]
    if len(set(corpus)) != len(corpus):
        raise RuntimeError("generator produced duplicate UA strings")
    return corpus


def _rate(total, elapsed):
    return total / elapsed if elapsed > 0 else float("inf")


def _verdict(label, ratio):
    if ratio >= 1.0:
        return f"{label}: {ratio:.2f}x vs baseline"
    return f"{label}: {ratio:.2f}x vs baseline (baseline {1.0 / ratio:.2f}x faster)"


def _row(label, parses, elapsed, rate, ratio=None):
    ratio_str = f"{ratio:.2f}x" if ratio is not None else "-"
    print(f"{label:<50} {parses:>12,} {elapsed:9.3f}s {rate:>14,.0f} {ratio_str:>8}")


# Repeat counts: sized for ~0.3-1 s per measurement on a typical machine.
_SAMPLE_CYCLES = 400_000          # cached: cycles x 10 UAs = 4M parses/trial
_SNAPSHOT_PER_CATEGORY = 3_000    # snapshot corpus size per category
_UNCACHED_REPEATS = 150           # per category: 3,000 x 150 = 450k parses/trial
_MIXED_REPEATS = 75               # mixed: 9,000 x 75 = 675k parses/trial
_UNIQUE_TOTAL = 240_000           # fresh unique parses per category / mixed
_UNIQUE_ROUND_SIZE = 5_000
_UNIQUE_START = 1_000_000         # offsets so timed strings are never reused


def main() -> int:
    bench_start = time.perf_counter()
    print("smoluaparser benchmark")
    print(f"Python {sys.version.split()[0]}  ({sys.executable})")
    print("stdlib only; timings via time.perf_counter, GC off while timing.")

    # --- sanity checks (untimed) -------------------------------------------
    for _label, ua in SAMPLE_UAS:
        result = parse(ua)
        if not result.app_name:
            raise RuntimeError(f"sample UA did not parse an app: {ua!r}")
        if naive_regex_parse(ua)[3] != result.app_name:
            raise RuntimeError(f"baseline disagrees on app for: {ua!r}")
    category_corpora = {
        name: _make_corpus(gen, _SNAPSHOT_PER_CATEGORY)
        for name, gen in _CATEGORIES
    }
    expected_first = {
        "Desktop Chrome": ("Chrome", "Windows"),  # generator index 0 = Windows
        "Android Chrome": ("Chrome", "Android"),
        "iOS Safari": ("Safari", "iOS"),
    }
    for name, corpus in category_corpora.items():
        r = _parse_uncached(corpus[0]) if _parse_uncached else parse(corpus[0])
        app, os_name = expected_first[name]
        if (r.app_name, r.os_name) != (app, os_name):
            raise RuntimeError(f"generated {name} UA mis-parsed: {corpus[0]!r} -> {r!r}")
    mixed_corpus = _make_corpus(gen_mixed, 3 * _SNAPSHOT_PER_CATEGORY)
    clear_cache()
    for ua in SAMPLE_STRINGS:  # warm the cache for the cached benchmark
        parse(ua)

    # --- [1] cached ---------------------------------------------------------
    print("\n[1] Cached throughput -- parse() on 10 repeated UAs (best of 3)")
    print(f"{'Benchmark':<50} {'parses':>12} {'elapsed':>10} {'parses/sec':>14} {'vs base':>8}")
    cached_elapsed, cached_total = _best_of(parse, SAMPLE_STRINGS, _SAMPLE_CYCLES, 3)
    cached_rate = _rate(cached_total, cached_elapsed)
    _row("parse() cached (10 UAs)", cached_total, cached_elapsed, cached_rate)
    empty_elapsed, empty_total = _time_empty_loop(SAMPLE_STRINGS, _SAMPLE_CYCLES)
    _row("(empty loop overhead, no parse call)",
         empty_total, empty_elapsed, _rate(empty_total, empty_elapsed))
    print("    Note: cached rate above includes Python loop + call overhead;")
    print("    the empty-loop row shows that harness ceiling for comparison.")

    # --- [2] uncached -------------------------------------------------------
    print("\n[2] Uncached throughput")
    print("    parse() unique-fresh: 240k brand-new strings per row, cache")
    print("    cleared between 5k rounds (no hits, hash computed on insert).")
    print("    _parse_uncached: fixed snapshot corpus looped (best of 2),")
    print("    450k parses/category, 675k mixed.")
    uncached_rates = {}
    unique_results = {}
    for name, gen in _CATEGORIES:
        unique_results[name] = _time_parse_unique(
            gen, _UNIQUE_TOTAL, _UNIQUE_ROUND_SIZE, _UNIQUE_START)
    mixed_unique = _time_parse_unique(
        gen_mixed, _UNIQUE_TOTAL, _UNIQUE_ROUND_SIZE, _UNIQUE_START)
    for name, _gen in _CATEGORIES:
        if _parse_uncached is not None:
            el, tot = _best_of(_parse_uncached, category_corpora[name],
                               _UNCACHED_REPEATS, 2)
            uncached_rates[name] = (el, tot, _rate(tot, el))
    mixed_uncached = None
    if _parse_uncached is not None:
        el, tot = _best_of(_parse_uncached, mixed_corpus, _MIXED_REPEATS, 2)
        mixed_uncached = (el, tot, _rate(tot, el))

    print(f"\n    {'Category':<22} {'parse() unique-fresh':>22} {'_parse_uncached':>17}")
    print(f"    {'':<22} {'parses/sec':>22} {'parses/sec':>17}")
    for name, _gen in _CATEGORIES:
        el, tot = unique_results[name]
        raw = f"{uncached_rates[name][2]:>17,.0f}" if name in uncached_rates else f"{'n/a':>17}"
        print(f"    {name:<22} {_rate(tot, el):>22,.0f} {raw}")
    raw = f"{mixed_uncached[2]:>17,.0f}" if mixed_uncached else f"{'n/a':>17}"
    print(f"    {'Mixed (interleaved)':<22} {_rate(mixed_unique[1], mixed_unique[0]):>22,.0f} {raw}")

    # --- [3] naive regex baseline -------------------------------------------
    print("\n[3] Naive regex baseline comparison (mixed corpus)")
    print("    Baseline: precompiled re patterns tried in order (Android, iOS,")
    print("    Windows, macOS; then Chrome/CriOS, Firefox, Safari), plain tuple")
    print("    result, strictly less coverage/work than smoluaparser.")
    base_elapsed, base_total = _best_of(naive_regex_parse, mixed_corpus,
                                        _MIXED_REPEATS, 2)
    base_rate = _rate(base_total, base_elapsed)
    print(f"{'Benchmark':<50} {'parses':>12} {'elapsed':>10} {'parses/sec':>14} {'vs base':>8}")
    _row("naive regex baseline (mixed snapshot)", base_total, base_elapsed,
         base_rate, 1.0)
    if mixed_uncached is not None:
        el, tot, rate = mixed_uncached
        _row("smoluaparser _parse_uncached (mixed snapshot)", tot, el, rate,
             rate / base_rate)
        print("    " + _verdict("Uncached speedup", rate / base_rate))
    el, tot = mixed_unique
    rate = _rate(tot, el)
    _row("smoluaparser parse() unique-fresh (mixed) †", tot, el, rate,
         rate / base_rate)
    print("    " + _verdict("parse() unique-fresh speedup", rate / base_rate))
    _row("smoluaparser parse() cached (10 UAs) †", cached_total, cached_elapsed,
         cached_rate, cached_rate / base_rate)
    print("    " + _verdict("Cached speedup", cached_rate / base_rate))
    print("    † own corpus (fresh-generated / 10 repeated UAs), same generators;")
    print("      the _parse_uncached row is the same-corpus comparison.")

    print(f"\nTotal bench wall time: {time.perf_counter() - bench_start:.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
