"""smoluaparser — a very fast user-agent parser for major platforms.

Parses a user-agent string into::

    Result(os_name, os_version, device_model, app_name, app_version)

e.g. ``Result("Android", "14", "Pixel 8", "Chrome", "120.0.0.0")``.

Scope: major desktop/mobile OSes (Windows, macOS, iOS, Android, Linux,
ChromeOS), major browsers (Chrome, Edge, Firefox, Safari, Opera, Samsung
Internet), and app identification from the leading token of
standalone app UAs (leading-token apps, CLI clients, …).
Exotic/legacy shapes (bots, social-media apps, Facebook brackets,
legacy browsers, …) are intentionally not special-cased.

Why it is fast
--------------
* No regular expressions.  Browser UAs look like ``Mozilla/5.0 (<platform>) …``
  so the platform segment is located with two C-speed ``str.find`` calls and
  dispatched on its first characters; browser/app versions are located with
  C-speed substring searches for their tokens in specificity order.
* Results are memoised in a bounded dict (8,192 entries, UAs up to ~4 KiB;
  cleared wholesale when full).
  Real traffic repeats UA strings constantly, so repeat parses are a
  single dict lookup.
* ``parse`` never raises for ordinary inputs of any type: ``None``,
  bytes, wrong types, and malformed strings all yield a ``Result``.
"""

import sys
from typing import NamedTuple, cast

__all__ = [
    "__version__",
    "Result",
    "UserAgent",
    "parse",
    "parse_ua",
    "parse_user_agent",
    "clear_cache",
    "cache_size",
]

__version__ = "1.0.0"

_MAX_CACHE = 8192
_MAX_CACHE_BYTES = 4096  # larger UAs are parsed but not retained in cache


class Result(NamedTuple):
    """Immutable parse result.  Unknown fields are empty strings."""

    os_name: str = ""
    os_version: str = ""
    device_model: str = ""
    app_name: str = ""
    app_version: str = ""

    @property
    def os(self) -> str:
        return self.os_name

    @property
    def device(self) -> str:
        return self.device_model

    @property
    def app(self) -> str:
        return self.app_name

    @property
    def browser(self) -> str:
        return self.app_name


UserAgent = Result

_EMPTY = Result()
_Result = Result
_Result_new = tuple.__new__
_getsizeof = sys.getsizeof
_cache: dict[str, Result] = {}

# Windows NT kernel version -> marketing version.  Windows 11 also reports
# NT 10.0 and is indistinguishable from Windows 10 in UA strings.
_WIN_NT = {
    "10.0": "10",
    "6.4": "10",
    "6.3": "8.1",
    "6.2": "8",
    "6.1": "7",
    "6.0": "Vista",
    "5.2": "XP",
    "5.1": "XP",
    "5.0": "2000",
    "4.0": "NT 4.0",
}

# Canonical names for package-style app tokens.
_APP_CANON = {
    "okhttp": "OkHttp",
}


def clear_cache() -> None:
    """Drop all memoised results."""
    _cache.clear()


def cache_size() -> int:
    """Number of memoised entries (0–8192)."""
    return len(_cache)


# --- Helpers ---

def _clean_ver(v: str) -> str:
    """Normalise a non-simple version token (strip ';', '(', '-', trailing punct)."""
    if not v:
        return ""
    if not v[-1].isdigit():
        # Terminated by ';'/'(' without a space, or trailing ')', ']', ','.
        s = v.find(";")
        if s != -1:
            v = v[:s]
        p = v.find("(")
        if p != -1:
            v = v[:p]
        s = v.find("-")
        if s > 0:
            v = v[:s]
        return v.rstrip(");],.")
    # Digit-ending tokens can still be ';'-terminated ("1.2.3;456").
    s = v.find(";")
    if s != -1:
        v = v[:s]
    s = v.find("-")  # "10.21.1-release.0" -> "10.21.1"
    if s > 0:
        v = v[:s]
    return v


def _ver(ua: str, start: int) -> str:
    """Version token at ``start`` until space/';'/'(' or end."""
    j = ua.find(" ", start)
    v = ua[start:] if j == -1 else ua[start:j]
    if not v or not v[-1].isdigit() or ";" in v or "-" in v:
        return _clean_ver(v)
    return v


def _seg_ver(p: str, start: int) -> str:
    j = p.find(";", start)
    return p[start:] if j == -1 else p[start:j]


def _is_locale(seg: str) -> bool:
    """Return True for locale codes like 'en', 'en_US', 'zh-Hans-CN'."""
    n = len(seg)
    if n == 2:
        return seg.isalpha()
    if n > 2 and seg[:2].isalpha() and (seg[2] == "_" or seg[2] == "-"):
        tail = seg[3:]
        if tail.isalpha():
            return True
        if "-" in tail or "_" in tail:
            return tail.replace("-", "").replace("_", "").isalpha()
    return False


def _clean_device(dev: str) -> str:
    """Strip trailing ';…' segments and ' Build/…' suffixes from a model."""
    s = dev.find(";")
    if s != -1:
        dev = dev[:s]
    b = dev.find(" Build/")
    if b != -1:
        dev = dev[:b]
    dev = dev.strip()
    if dev == "K":  # Chrome reduced-UA placeholder, not a model
        return ""
    if dev and (dev[0] == "s" or dev[0] == "A") and (
        dev.startswith("sdk_gphone") or dev.startswith("Android SDK")
    ):
        return "Android Emulator"
    return dev


def _android_dev(ua: str, ds: int, cl: int) -> str:
    """Extract Android device model from ua[ds:cl] when multiple segments remain."""
    for _ in range(4):
        k = ua.find(";", ds, cl)
        first = (ua[ds:cl] if k == -1 else ua[ds:k]).strip()
        if (
            first in ("Mobile", "Tablet")
            or first.startswith(("Build/", "rv:"))
            or (" " not in first and _is_locale(first))
        ):
            if k == -1:
                return ""
            ds = k + 1
            if ds < cl and ua[ds] == " ":
                ds += 1
            continue
        break
    return _clean_device(ua[ds:cl])


def _android(p: str, a: int) -> tuple[str, str, str]:
    """Parse an Android platform segment.  ``a`` indexes 'Android ' in p."""
    start = a + 8
    j = p.find(";", start)
    ver = (p[start:] if j == -1 else p[start:j]).strip()

    # Some app parens put the model *before* the Android segment:
    #   "SM-G998B; Android 13; SDK 33"   or   "SM-G998B Android 13"
    # (Standard Mozilla/Dalvik parens start "Linux;" or "Android ".)
    if not (p.startswith("Linux;") or p.startswith("Android ")):
        prev_semi = p.rfind(";", 0, a)
        if prev_semi > 0:
            prev = p[p.rfind(";", 0, prev_semi) + 1:prev_semi].strip()
        elif prev_semi == -1:
            prev = p[:a].strip()
        else:
            prev = ""
        if prev and prev not in ("Linux", "U"):
            if prev[:8].lower() == "samsung " and prev[8:].startswith("SM-"):
                prev = prev[8:]
            return "Android", ver, _clean_device(prev)

    if j == -1:
        return "Android", ver, ""
    dev_start = j + 1
    n = len(p)
    if dev_start < n and p[dev_start] == " ":
        dev_start += 1

    # Fast path: the model is the sole remaining segment (standard
    # Chrome-Android shape, no ';' after it) — classify it in place.
    if p.find(";", dev_start) == -1 and dev_start < n and p[dev_start] != " " and p[-1] != " ":
        b = p.find(" Build/", dev_start)
        if b != -1:
            if (p[dev_start] == "B" or p[dev_start] == "r") and p.startswith(("Build/", "rv:"), dev_start):
                return "Android", ver, ""
            dev = p[dev_start:b]
            if dev[-1] == " ":
                dev = dev.rstrip()
        else:
            seg = p[dev_start:]
            if seg in ("Mobile", "Tablet") or seg.startswith(("Build/", "rv:")):
                return "Android", ver, ""
            if " " not in seg and _is_locale(seg):
                return "Android", ver, ""
            dev = seg
        if dev == "K":
            return "Android", ver, ""
        if dev and (dev[0] == "s" or dev[0] == "A") and (
            dev.startswith("sdk_gphone") or dev.startswith("Android SDK")
        ):
            return "Android", ver, "Android Emulator"
        return "Android", ver, dev

    return "Android", ver, _android_dev(p, dev_start, n)


def _ios_ver(p: str) -> tuple[str, str, str]:
    """iPhone/iPad/iPod platform -> (iOS, version, device)."""
    semi = p.find(";")
    dev = (p if semi == -1 else p[:semi]).strip()
    i = -1
    for marker in ("iPhone OS ", "CPU OS ", "CPU iPhone ", "iOS ", " OS "):
        i = p.find(marker)
        if i != -1:
            i += len(marker)
            break
    if i == -1:
        return "iOS", "", dev
    n = len(p)
    while i < n and p[i] == " ":  # tolerate "iPhone OS  7_0"
        i += 1
    end = p.find(" ", i)
    if end == -1:
        end = n
    sm = p.find(";", i, end)
    if sm != -1:
        end = sm
    ver = p[i:end]
    if "_" in ver:
        ver = ver.replace("_", ".")
    return "iOS", ver, dev


def _cros(p: str) -> tuple[str, str, str]:
    # "CrOS x86_64 14541.0.0" -> version follows the architecture token.
    i = p.find(" ", 4)
    if i == -1:
        return "ChromeOS", "", ""
    j = p.find(" ", i + 1)
    if j == -1:
        return "ChromeOS", "", ""
    start = j + 1
    n = len(p)
    end = p.find(" ", start)
    if end == -1:
        end = n
    sm = p.find(";", start, end)
    if sm != -1:
        end = sm
    return "ChromeOS", p[start:end], ""


def _platform(p: str) -> tuple[str, str, str]:
    """Platform segment (inside the first parens) -> (os, version, device)."""
    if not p:
        return "", "", ""
    if p[0] in " \t":  # "( Windows NT …)" padding
        p = p.lstrip()
        if not p:
            return "", "", ""
    c = p[0]

    if c == "W":
        if p.startswith("Windows NT "):
            raw = _seg_ver(p, 11)
            ver = _WIN_NT.get(raw)
            if ver is None:
                raw = raw.strip()
                ver = _WIN_NT.get(raw, raw)
            return "Windows", ver, ""
        if p.startswith("Windows Phone"):
            return "Windows Phone", _seg_ver(p, 14).strip(), ""
        if p.startswith("Windows "):
            # Spelled-out versions: "(Windows 2000; …)", "(Windows 3.1)".
            return "Windows", _seg_ver(p, 8).strip(), ""
        if p.startswith("Windows;") or p == "Windows":
            # Bare "(Windows; U; …)" / "(Windows; U; Windows NT 6.1; …)".
            i = p.find("Windows NT ")
            if i != -1:
                raw = _seg_ver(p, i + 11).strip()
                return "Windows", _WIN_NT.get(raw, raw), ""
            return "Windows", "", ""
    elif c == "M":
        if p.startswith("Macintosh"):
            i = p.find("Mac OS X ")
            off = 9
            if i == -1:  # "(Macintosh; OS X 10.10.2; …)" / "MacOS X …"
                i = p.find("OS X ")
                off = 5
            if i == -1:
                return "macOS", "", ""
            start = i + off
            end = p.find(";", start)
            if end == -1:
                end = len(p)
            sp = p.find(" ", start, end)
            if sp != -1:
                end = sp
            ver = p[start:end]
            if ver and not ver[0].isdigit():  # e.g. "Mac OS X Mach-O"
                ver = ""
            elif "_" in ver:
                ver = ver.replace("_", ".")
            return "macOS", ver, ""
    elif c == "i":
        if p.startswith(("iPhone", "iPad", "iPod")):
            return _ios_ver(p)
    elif c == "L" or c == "A":
        a = p.find("Android ")
        if a != -1:
            return _android(p, a)
        return ("Linux", "", "") if c == "L" else ("Android", "", "")
    elif c == "X" and p.startswith("X11"):
        # "X11; Linux x86_64", "X11; CrOS …", "X11; FreeBSD amd64", …
        rest = p[5:] if p.startswith("X11; ") else p[4:].lstrip()
        if rest.startswith("CrOS"):
            return _cros(rest)
        if rest.startswith("Linux"):
            return "Linux", "", ""
        # "(X11; U; Linux …)" / "(X11; Ubuntu; Linux …)" / "(X11; Datanyze; Linux …)"
        if rest.find("; Linux") != -1:
            return "Linux", "", ""
        i = rest.find("; CrOS ")
        if i != -1:
            return _cros(rest[i + 2:])
        name = rest.partition(";")[0].partition(" ")[0]
        if name == "U":  # "(X11; U; FreeBSD …)"
            rest = rest.partition(";")[2].lstrip()
            name = rest.partition(";")[0].partition(" ")[0]
        if name:
            return name, "", ""
        return "", "", ""
    elif c == "C":
        if p.startswith("CrOS"):
            return _cros(p)

    # App parens that put the model before the Android segment
    # ("SM-G998B; Android 13; …") reach _android via this search.
    a = p.find("Android ")
    if a != -1:
        return _android(p, a)
    return "", "", ""


# --- Browser detection inside a Mozilla UA (search from ``pos``) ---

def _edg_ver(ua: str, e: int) -> int:
    """If the 'Edg' at e is a real Edge token, return version start index."""
    n = len(ua)
    if e + 3 >= n:
        return -1
    ch = ua[e + 3]
    if ch == "/":
        return e + 4
    if ch == "A" or ch == "W":  # EdgA/ (Android), EdgW/
        return e + 5 if ua[e + 4:e + 5] == "/" else -1
    if ch == "i" and ua[e + 4:e + 7] == "OS/":  # EdgiOS/
        return e + 7
    return -1


def _mozilla_app(ua: str, pos: int, os_name: str) -> tuple[str, str]:
    """(app, version) for a Mozilla UA; searches ua[pos:]."""
    if os_name == "iOS":
        # Every non-Safari iOS browser token ends in "iOS/" (CriOS, FxiOS,
        # EdgiOS, OPiOS) — one find + a 4-char dispatch replaces up to five
        # probes. Safari has no "iOS/" token, so it takes the Version/
        # shortcut instead. Unknown "iOS/" contexts fall through to the
        # remaining probes below.
        ii = ua.find("iOS/", pos)
        if ii >= 3:
            pre = ua[ii - 1:ii + 3]
            if pre == "riOS":
                return "Chrome", _ver(ua, ii + 4)
            if pre == "xiOS":
                return "Firefox", _ver(ua, ii + 4)
            if pre == "giOS":
                vs = _edg_ver(ua, ii - 3)
                if vs != -1:
                    return "Microsoft Edge", _ver(ua, vs)
            elif pre == "PiOS":
                return "Opera", _ver(ua, ii + 4)
        elif ii == -1:
            v = ua.find("Version/", pos)
            if v != -1 and ua.find("Safari/", pos) != -1:
                return "Safari", _ver(ua, v + 8)
        e = ua.find("Edg", pos)
        if e != -1:
            vs = _edg_ver(ua, e)
            if vs != -1:
                return "Microsoft Edge", _ver(ua, vs)
        if ii != -1:
            i = ua.find("OPiOS/", pos)
            if i != -1:
                return "Opera", _ver(ua, i + 6)
            v = ua.find("Version/", pos)
            if v != -1 and ua.find("Safari/", pos) != -1:
                return "Safari", _ver(ua, v + 8)
            i = ua.find("CriOS/", pos)
            if i != -1:
                return "Chrome", _ver(ua, i + 6)
            i = ua.find("FxiOS/", pos)
            if i != -1:
                return "Firefox", _ver(ua, i + 6)

    c = ua.find("Chrome/", pos)
    if c != -1:
        # Chromium-based wrappers carry Chrome/ too; they win.  Plain
        # Chrome UAs end in the fixed "Safari/537.36" token — wrappers
        # (Edge/Opera/Samsung) always append their token after it (or,
        # for Samsung, anywhere on Android), so gate the extra scans.
        if os_name == "Android":
            i = ua.find("SamsungBrowser/", pos)
            if i != -1:
                return "Samsung Internet", _ver(ua, i + 15)
        if not ua.endswith("Safari/537.36"):
            e = ua.find("Edg", pos)
            if e != -1:
                vs = _edg_ver(ua, e)
                if vs != -1:
                    return "Microsoft Edge", _ver(ua, vs)
                i = ua.find("Edge/", e)  # legacy EdgeHTML
                if i != -1:
                    return "Microsoft Edge", _ver(ua, i + 5)
            i = ua.find("OPR/", pos)
            if i != -1:
                return "Opera", _ver(ua, i + 4)
            if os_name != "Android":  # Android Samsung already checked above
                i = ua.find("SamsungBrowser/", pos)
                if i != -1:
                    return "Samsung Internet", _ver(ua, i + 15)
        return "Chrome", _ver(ua, c + 7)

    f = ua.find("Firefox/", pos)
    if f != -1:
        return "Firefox", _ver(ua, f + 8)

    if ua.find("Safari/", pos) != -1:
        v = ua.find("Version/", pos)
        if v != -1:
            return "Safari", _ver(ua, v + 8)
        return "Safari", ""
    return "", ""


# --- Non-Mozilla (standalone app / client) user-agents ---

def _paren_platform(ua: str) -> tuple[str, str, str]:
    o = ua.find("(")
    if o == -1:
        return "", "", ""
    cl = ua.find(")", o)
    seg = ua[o + 1:] if cl == -1 else ua[o + 1:cl]
    return _platform(seg)


def _generic_app(ua: str) -> tuple[str, str]:
    """(app, version) from the leading token of a non-Mozilla UA."""
    slash = ua.find("/")
    paren = ua.find("(")
    if slash != -1 and (paren == -1 or slash < paren):
        name = ua[:slash].strip().lstrip("[")
        return _APP_CANON.get(name, name), _ver(ua, slash + 1)
    # "Some App 1.2.3 (…)" shape: name is the first word, version the next.
    end = len(ua)
    sp = ua.find(" ")
    if sp != -1:
        end = min(end, sp)
    if paren != -1:
        end = min(end, paren)
    name = ua[:end].strip()
    ver = ""
    if sp != -1 and sp < len(ua):
        nxt = ua.find(" ", sp + 1)
        pe = ua.find("(", sp + 1)
        vend = len(ua)
        if nxt != -1:
            vend = min(vend, nxt)
        if pe != -1:
            vend = min(vend, pe)
        ver = ua[sp + 1:vend]
    if paren == -1 and not (ver and ver[0].isdigit()):
        # No slash token, no parens, no version-looking second word:
        # not an app UA (e.g. "this is not a user agent").
        return "", ""
    return _APP_CANON.get(name, name), ver


def _parse_non_mozilla(ua: str) -> Result:
    os_name, os_ver, dev = _paren_platform(ua)
    app, ver = _generic_app(ua)
    return _Result_new(_Result, (os_name, os_ver, dev, app, ver))


def _parse_other(ua: str) -> Result:
    """Parse non-'Mozilla/5.0 (' UAs (legacy Mozilla, no parens, apps)."""
    if ua.startswith("Mozilla/"):
        o = ua.find("(")
        if o == -1:
            app, ver = _mozilla_app(ua, 0, "")
            return _Result_new(_Result, ("", "", "", app, ver))
        cl = ua.find(")", o)
        if cl == -1:
            os_name, os_ver, dev = _platform(ua[o + 1:])
            return _Result_new(_Result, (os_name, os_ver, dev, "", ""))
        os_name, os_ver, dev = _platform(ua[o + 1:cl])
        app, ver = _mozilla_app(ua, cl + 1, os_name)
        return _Result_new(_Result, (os_name, os_ver, dev, app, ver))
    return _parse_non_mozilla(ua)


# --- Core entry point ---

def _parse_uncached(ua: str) -> Result:
    # tuple.__new__(Result, …) below bypasses NamedTuple.__new__ validation
    # (~100ns saved per cold parse); all call sites pass exactly five strs.
    if not ua.startswith("Mozilla/5.0 ("):
        if not ua:
            return _EMPTY
        if ua[0] in " \t\r\n\x0b\x0c\xa0":  # hand-built headers may pad
            ua = ua.lstrip()
            if not ua:
                return _EMPTY
        if not ua.startswith("Mozilla/5.0 ("):
            return _parse_other(ua)

    cl = ua.find(")", 13)
    if cl == -1:
        os_name, os_ver, dev = _platform(ua[13:])
        return _Result_new(_Result, (os_name, os_ver, dev, "", ""))

    pos = cl + 1
    if cl == 13:
        os_name = os_ver = dev = ""
    else:
        c = ua[13]
        if c == "W":
            if ua.startswith("Windows NT 10.0;", 13):
                os_name = "Windows"
                os_ver = "10"
                dev = ""
            elif ua.startswith("Windows NT ", 13):
                os_name = "Windows"
                j = ua.find(";", 24, cl)
                raw = ua[24:cl if j == -1 else j]
                ver_mapped = _WIN_NT.get(raw)
                if ver_mapped is None:
                    raw = raw.strip()
                    os_ver = _WIN_NT.get(raw, raw)
                else:
                    os_ver = ver_mapped
                dev = ""
            else:
                os_name, os_ver, dev = _platform(ua[13:cl])
        elif c == "L" and ua.startswith("Linux; Android ", 13):
            os_name = "Android"
            j = ua.find(";", 28, cl)
            if j == -1:
                os_ver = ua[28:cl].strip()
                dev = ""
            else:
                os_ver = ua[28:j]
                if " " in os_ver or "\t" in os_ver:
                    os_ver = os_ver.strip()
                # ua[cl] == ")" != " ", so ua[j + 1] is always in bounds.
                ds = j + 2 if ua[j + 1] == " " else j + 1
                b = ua.find(" Build/", ds, cl)
                if b != -1 and ua.find(";", ds, b) == -1:
                    fc = ua[ds]
                    if fc == " ":
                        dev = _android_dev(ua, ds, cl)
                    elif (fc == "B" or fc == "r") and ua.startswith(("Build/", "rv:"), ds):
                        dev = ""
                    else:
                        dev = ua[ds:b]
                        if dev[-1] == " ":
                            dev = dev.rstrip()
                        if dev == "K":
                            dev = ""
                        elif (fc == "s" or fc == "A") and (
                            dev.startswith("sdk_gphone") or dev.startswith("Android SDK")
                        ):
                            dev = "Android Emulator"
                elif b == -1 and ua.find(";", ds, cl) == -1 and ds < cl and ua[ds] != " " and ua[cl - 1] != " ":
                    seg = ua[ds:cl]
                    fc = seg[0]
                    if len(seg) == 1:
                        dev = "" if fc == "K" else seg
                    elif seg in ("Mobile", "Tablet") or ((fc == "B" or fc == "r") and seg.startswith(("Build/", "rv:"))):
                        dev = ""
                    elif " " not in seg and _is_locale(seg):
                        dev = ""
                    elif (fc == "s" or fc == "A") and (
                        seg.startswith("sdk_gphone") or seg.startswith("Android SDK")
                    ):
                        dev = "Android Emulator"
                    else:
                        dev = seg
                else:
                    dev = _android_dev(ua, ds, cl)
        elif c == "i":
            if ua.startswith("iPhone; CPU iPhone OS ", 13):
                os_name = "iOS"
                dev = "iPhone"
                i = 35
            elif ua.startswith("iPad; CPU OS ", 13):
                os_name = "iOS"
                dev = "iPad"
                i = 26
            else:
                os_name, os_ver, dev = _platform(ua[13:cl])
                i = -1
            if i != -1:
                while ua[i] == " ":
                    i += 1
                end = ua.find(" ", i, cl)
                os_ver = ua[i:cl if end == -1 else end]
                if ";" in os_ver:
                    os_ver = os_ver[:os_ver.find(";")]
                os_ver = os_ver.replace("_", ".")
            if os_name == "iOS":
                if ua.startswith(" AppleWebKit/605.1.15 (KHTML, like Gecko) Version/", pos):
                    if ua.endswith(" Mobile/15E148 Safari/604.1"):
                        v = ua[pos + 50:-27]
                        if v and " " not in v:
                            if ";" in v or "-" in v or not v[-1].isdigit():
                                v = _clean_ver(v)
                            return _Result_new(_Result, (os_name, os_ver, dev, "Safari", v))
                app, ver = _mozilla_app(ua, pos, os_name)
                return _Result_new(_Result, (os_name, os_ver, dev, app, ver))
        elif c == "M":
            if ua.startswith("Macintosh; Intel Mac OS X 10_15_7)", 13):
                os_name = "macOS"
                os_ver = "10.15.7"
                dev = ""
            elif ua.startswith("Macintosh; Intel Mac OS X ", 13):
                os_name = "macOS"
                end = ua.find(";", 39, cl)
                os_ver = ua[39:cl if end == -1 else end]
                if os_ver == "10_15_7":
                    os_ver = "10.15.7"
                else:
                    if " " in os_ver:
                        os_ver = os_ver[:os_ver.find(" ")]
                    if os_ver and not os_ver[0].isdigit():
                        os_ver = ""
                    elif "_" in os_ver:
                        os_ver = os_ver.replace("_", ".")
                dev = ""
            else:
                os_name, os_ver, dev = _platform(ua[13:cl])
        elif c == "X" and ua.startswith("X11; Linux", 13):
            os_name = "Linux"
            os_ver = ""
            dev = ""
        else:
            os_name, os_ver, dev = _platform(ua[13:cl])

    if ua.startswith(" AppleWebKit/537.36 (KHTML, like Gecko) Chrome/", pos) and os_name != "iOS":
        if ua.endswith(" Safari/537.36"):
            vs = pos + 47
            v = ua[vs:-21] if ua.endswith(" Mobile Safari/537.36") else ua[vs:-14]
            if v and " " not in v:
                if ";" in v or "-" in v or not v[-1].isdigit():
                    v = _clean_ver(v)
                return _Result_new(_Result, (os_name, os_ver, dev, "Chrome", v))

    app, ver = _mozilla_app(ua, pos, os_name)
    return _Result_new(_Result, (os_name, os_ver, dev, app, ver))


def parse(ua: str | bytes | None) -> Result:
    """Parse a user-agent string into a ``Result``.  Never raises.

    Accepts ``str`` or ``bytes``; ``None``, empty input, and any other
    type yield an all-empty ``Result``.
    """
    if type(ua) is str:
        try:
            return _cache[ua]
        except KeyError:
            pass
        if not ua:
            return _EMPTY
        try:
            result = _parse_uncached(ua)
        except Exception:
            result = _EMPTY
        if len(ua) <= 992 or _getsizeof(ua) <= _MAX_CACHE_BYTES:  # bound memory by bytes, not entries
            if len(_cache) >= _MAX_CACHE:
                _cache.clear()
            _cache[ua] = result
        return result
    try:
        if ua is None:
            return _EMPTY
        t = type(ua)  # true type: immune to __class__ spoofing
        if t is bytes:
            return parse(ua.decode("utf-8", "ignore"))
        if issubclass(t, bytes):
            return parse(bytes.decode(cast(bytes, ua), "utf-8", "ignore"))
        if issubclass(t, str):  # pyright: ignore[reportUnnecessaryIsInstance]
            return parse(str.__getitem__(cast(str, ua), slice(None)))
    except Exception:
        return _EMPTY
    return _EMPTY


# Aliases
parse_ua = parse
parse_user_agent = parse
