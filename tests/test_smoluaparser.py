"""Tests for smoluaparser (unittest only; run with plain unittest).

Run from the project root with::

    python3 -m unittest discover -s tests -v

API under test: ``from smoluaparser import parse, Result`` where
``parse(ua: str | bytes | None) -> Result(os_name, os_version,
device_model, app_name, app_version)`` and unknown fields are ``""``.
Windows NT mapping: 10.0 -> "10", 6.3 -> "8.1", 6.1 -> "7", 5.1 -> "XP".
Desktop ``device_model`` is ``""`` (the UA carries no model).

Scope: major platforms/browsers/apps only (Windows/macOS/iOS/Android/
Linux/ChromeOS; Chrome/Edge/Firefox/Safari/Opera/Samsung Internet;
standalone app tokens (generic leading-token parsing) and
generic CLI tokens).  No bots, social-media, or legacy/exotic cases.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from smoluaparser import Result, cache_size, clear_cache, parse

EMPTY = Result("", "", "", "")


# --------------------------------------------------------------------------
# Desktop browsers
# --------------------------------------------------------------------------

WIN_CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
WIN_EDGE = WIN_CHROME + " Edg/120.0.2210.91"
WIN_OPERA = WIN_CHROME + " OPR/106.0.4998.70"
WIN_FIREFOX = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) "
    "Gecko/20100101 Firefox/121.0"
)
WIN7_CHROME = (
    "Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36"
)
WIN_XP_FIREFOX = "Mozilla/5.0 (Windows NT 5.1; rv:52.0) Gecko/20100101 Firefox/52.0"
MAC_SAFARI = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.2 Safari/605.1.15"
)
MAC_CHROME = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
LINUX_CHROME = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
CHROMEOS = (
    "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
WIN81_TRIDENT = "Mozilla/5.0 (Windows NT 6.3; WOW64; Trident/7.0; rv:11.0) like Gecko"
WIN10_TRIDENT = "Mozilla/5.0 (Windows NT 10.0; WOW64; Trident/7.0; rv:11.0) like Gecko"


class TestDesktop(unittest.TestCase):
    def setUp(self):
        clear_cache()

    def test_windows_chrome(self):
        # Windows NT 10.0 -> "10"; desktop device_model is "".
        self.assertEqual(
            parse(WIN_CHROME), Result("Windows", "10", "", "Chrome", "120.0.0.0")
        )

    def test_windows_edge_edg_token(self):
        self.assertEqual(
            parse(WIN_EDGE),
            Result("Windows", "10", "", "Microsoft Edge", "120.0.2210.91"),
        )

    def test_windows_firefox(self):
        self.assertEqual(
            parse(WIN_FIREFOX), Result("Windows", "10", "", "Firefox", "121.0")
        )

    def test_windows_opera_opr_token(self):
        self.assertEqual(
            parse(WIN_OPERA), Result("Windows", "10", "", "Opera", "106.0.4998.70")
        )

    def test_windows7_chrome_nt61_mapping(self):
        # Windows NT 6.1 -> "7".
        self.assertEqual(
            parse(WIN7_CHROME), Result("Windows", "7", "", "Chrome", "109.0.0.0")
        )

    def test_windows_xp_nt51_mapping(self):
        # Windows NT 5.1 -> "XP".
        self.assertEqual(
            parse(WIN_XP_FIREFOX), Result("Windows", "XP", "", "Firefox", "52.0")
        )

    def test_macos_safari(self):
        self.assertEqual(
            parse(MAC_SAFARI), Result("macOS", "10.15.7", "", "Safari", "17.2")
        )

    def test_macos_chrome(self):
        self.assertEqual(
            parse(MAC_CHROME), Result("macOS", "10.15.7", "", "Chrome", "120.0.0.0")
        )

    def test_linux_chrome(self):
        self.assertEqual(
            parse(LINUX_CHROME), Result("Linux", "", "", "Chrome", "120.0.0.0")
        )

    def test_chromeos(self):
        self.assertEqual(
            parse(CHROMEOS),
            Result("ChromeOS", "14541.0.0", "", "Chrome", "120.0.0.0"),
        )

    def test_windows81_trident_ua_has_no_app(self):
        # No IE support: Trident/rv UA yields only the OS (NT 6.3 -> "8.1");
        # app_name/app_version stay empty.
        self.assertEqual(parse(WIN81_TRIDENT), Result("Windows", "8.1", "", "", ""))

    def test_windows10_trident_ua_has_no_app(self):
        self.assertEqual(parse(WIN10_TRIDENT), Result("Windows", "10", "", "", ""))



# --------------------------------------------------------------------------
# Mobile browsers
# --------------------------------------------------------------------------

IPHONE_SAFARI = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 "
    "Mobile/15E148 Safari/604.1"
)
IPHONE_CRIOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.6099.119 "
    "Mobile/15E148 Safari/604.1"
)
IPHONE_FXIOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/121.0 "
    "Mobile/15E148 Safari/605.1.15"
)
IPAD_SAFARI = (
    "Mozilla/5.0 (iPad; CPU OS 17_2 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1"
)
IPAD_CRIOS = (
    "Mozilla/5.0 (iPad; CPU OS 17_2 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) CriOS/120.0.6099.119 Mobile/15E148 Safari/604.1"
)
ANDROID_PIXEL = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.6099.144 Mobile Safari/537.36"
)
ANDROID_SAMSUNG = (
    "Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)
ANDROID_TABLET = (
    # No "Mobile" token -> tablet form factor; model still extracted.
    "Mozilla/5.0 (Linux; Android 13; SM-X710) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
ANDROID_BUILD_PIXEL = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8 Build/AP2A.240905.003) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
    "Mobile Safari/537.36"
)
ANDROID_BUILD_SAMSUNG = (
    "Mozilla/5.0 (Linux; Android 13; SM-G998B Build/TP1A.220624.014) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
    "Mobile Safari/537.36"
)
ANDROID_EDGE = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36 EdgA/120.0.0.0"
)
ANDROID_FIREFOX = (
    # Firefox Android: form-factor segment, no device model in the UA.
    "Mozilla/5.0 (Android 14; Mobile; rv:121.0) Gecko/121.0 Firefox/121.0"
)
ANDROID_SAMSUNG_INTERNET = (
    "Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) SamsungBrowser/23.0 Chrome/115.0.0.0 "
    "Mobile Safari/537.36"
)


class TestMobile(unittest.TestCase):
    def setUp(self):
        clear_cache()

    def test_iphone_safari(self):
        self.assertEqual(
            parse(IPHONE_SAFARI), Result("iOS", "17.2", "iPhone", "Safari", "17.2")
        )

    def test_iphone_chrome_crios(self):
        self.assertEqual(
            parse(IPHONE_CRIOS),
            Result("iOS", "17.2", "iPhone", "Chrome", "120.0.6099.119"),
        )

    def test_iphone_firefox_fxios(self):
        self.assertEqual(
            parse(IPHONE_FXIOS),
            Result("iOS", "17.2", "iPhone", "Firefox", "121.0"),
        )

    def test_ipad_safari(self):
        self.assertEqual(
            parse(IPAD_SAFARI), Result("iOS", "17.2", "iPad", "Safari", "17.2")
        )

    def test_ipad_chrome_crios(self):
        self.assertEqual(
            parse(IPAD_CRIOS),
            Result("iOS", "17.2", "iPad", "Chrome", "120.0.6099.119"),
        )

    def test_android_pixel_chrome(self):
        self.assertEqual(
            parse(ANDROID_PIXEL),
            Result("Android", "14", "Pixel 8", "Chrome", "120.0.6099.144"),
        )

    def test_android_samsung_model(self):
        self.assertEqual(
            parse(ANDROID_SAMSUNG),
            Result("Android", "13", "SM-G998B", "Chrome", "120.0.0.0"),
        )

    def test_android_tablet_no_mobile_token(self):
        self.assertEqual(
            parse(ANDROID_TABLET),
            Result("Android", "13", "SM-X710", "Chrome", "120.0.0.0"),
        )

    def test_android_build_token_stripped_from_pixel_model(self):
        self.assertEqual(
            parse(ANDROID_BUILD_PIXEL),
            Result("Android", "14", "Pixel 8", "Chrome", "120.0.0.0"),
        )

    def test_android_build_token_stripped_from_samsung_model(self):
        self.assertEqual(
            parse(ANDROID_BUILD_SAMSUNG),
            Result("Android", "13", "SM-G998B", "Chrome", "120.0.0.0"),
        )

    def test_android_edge_edga_token(self):
        self.assertEqual(
            parse(ANDROID_EDGE),
            Result("Android", "14", "Pixel 8", "Microsoft Edge", "120.0.0.0"),
        )

    def test_android_firefox_mobile_segment(self):
        # "Mobile" is a form-factor flag, not a model; the UA carries no
        # device model, so device_model is "".
        self.assertEqual(
            parse(ANDROID_FIREFOX),
            Result("Android", "14", "", "Firefox", "121.0"),
        )

    def test_android_samsung_internet(self):
        self.assertEqual(
            parse(ANDROID_SAMSUNG_INTERNET),
            Result("Android", "13", "SM-G998B", "Samsung Internet", "23.0"),
        )


# --------------------------------------------------------------------------
# In-app / standalone app user-agents
# --------------------------------------------------------------------------

APP_PACKAGE_ANDROID = (
    "some.package.app/2023402031 (Linux; U; Android 13; en_US; "
    "SM-G998B; Build/TP1A.220624.014; wv) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Version/4.0 Chrome/120.0.6099.43 "
    "Mobile Safari/537.36"
)
SOMEAPP_IPHONE = "SomeApp/2.23.24.76 (iPhone; iOS 17_2; en_US)"
SOMEAPP_MODEL_FIRST = "SomeApp/10.4.0 (samsung SM-G998B; Android 13; en)"
SOMEAPP_RELEASE = (
    "SomeApp/10.21.1-release.0 (SM-G998B; Android 13; samsung; "
    "SM-G998B; o1s; ssc2q; en)"
)


class TestApps(unittest.TestCase):
    def setUp(self):
        clear_cache()

    def test_package_token_android(self):
        self.assertEqual(
            parse(APP_PACKAGE_ANDROID),
            Result("Android", "13", "SM-G998B", "some.package.app", "2023402031"),
        )

    def test_app_iphone(self):
        self.assertEqual(
            parse(SOMEAPP_IPHONE),
            Result("iOS", "17.2", "iPhone", "SomeApp", "2.23.24.76"),
        )

    def test_model_before_android_segment(self):
        # Model comes before the Android segment:
        # "SomeApp/... (samsung SM-G998B; Android 13; en)".
        self.assertEqual(
            parse(SOMEAPP_MODEL_FIRST),
            Result("Android", "13", "SM-G998B", "SomeApp", "10.4.0"),
        )

    def test_release_suffix_version(self):
        # "-release.0" suffix is stripped by the parser's version
        # normalisation ("10.21.1-release.0" -> "10.21.1").
        self.assertEqual(
            parse(SOMEAPP_RELEASE),
            Result("Android", "13", "SM-G998B", "SomeApp", "10.21.1"),
        )


# --------------------------------------------------------------------------
# CLI generic tokens
# --------------------------------------------------------------------------


class TestCliTokens(unittest.TestCase):
    def setUp(self):
        clear_cache()

    def test_curl(self):
        self.assertEqual(parse("curl/8.4.0"), Result("", "", "", "curl", "8.4.0"))

    def test_wget(self):
        self.assertEqual(parse("Wget/1.21.4"), Result("", "", "", "Wget", "1.21.4"))

    def test_python_requests(self):
        self.assertEqual(
            parse("python-requests/2.31.0"),
            Result("", "", "", "python-requests", "2.31.0"),
        )


# --------------------------------------------------------------------------
# Edge cases: None / empty / bytes / garbage / very long / cache / Result
# --------------------------------------------------------------------------


class TestEdgeCases(unittest.TestCase):
    def setUp(self):
        clear_cache()

    def test_none(self):
        self.assertEqual(parse(None), EMPTY)

    def test_empty_string(self):
        self.assertEqual(parse(""), EMPTY)

    def test_empty_bytes(self):
        self.assertEqual(parse(b""), EMPTY)

    def test_bytes_input(self):
        self.assertEqual(
            parse(WIN_CHROME.encode("utf-8")),
            Result("Windows", "10", "", "Chrome", "120.0.0.0"),
        )

    def test_bytes_and_str_agree(self):
        self.assertEqual(parse(WIN_CHROME.encode("utf-8")), parse(WIN_CHROME))

    def test_unknown_garbage_ua(self):
        self.assertEqual(parse("this is not a user agent"), EMPTY)

    def test_unknown_mozilla_platform(self):
        self.assertEqual(
            parse("Mozilla/5.0 (UnknownPlatform; FooBar 1.0) Something/9.9"), EMPTY
        )

    def test_very_long_ua(self):
        # Trailing padding must not affect the parsed fields.
        self.assertEqual(
            parse(WIN_CHROME + " " + "X" * 5000),
            Result("Windows", "10", "", "Chrome", "120.0.0.0"),
        )

    def test_wrong_types_yield_empty(self):
        # Lean parser never raises: non-str/bytes/None input -> EMPTY.
        for bad in (123, 1.5, ["x"], object()):
            with self.subTest(bad=type(bad).__name__):
                self.assertEqual(parse(bad), EMPTY)

    def test_cache_same_result_on_repeat(self):
        clear_cache()
        self.assertEqual(cache_size(), 0)
        first = parse(WIN_CHROME)
        self.assertEqual(cache_size(), 1)
        second = parse(WIN_CHROME)
        self.assertEqual(first, second)
        self.assertIs(first, second)
        self.assertEqual(cache_size(), 1)

    def test_clear_cache(self):
        parse(WIN_CHROME)
        parse(ANDROID_PIXEL)
        self.assertGreaterEqual(cache_size(), 2)
        clear_cache()
        self.assertEqual(cache_size(), 0)
        # Parsing again after a clear still gives the correct value.
        self.assertEqual(
            parse(WIN_CHROME), Result("Windows", "10", "", "Chrome", "120.0.0.0")
        )

    def test_result_tuple_unpacking(self):
        result = parse(WIN_CHROME)
        os_name, os_version, device_model, app_name, app_version = result
        self.assertEqual(os_name, "Windows")
        self.assertEqual(os_version, "10")
        self.assertEqual(device_model, "")
        self.assertEqual(app_name, "Chrome")
        self.assertEqual(app_version, "120.0.0.0")
        self.assertEqual(len(result), 5)
        self.assertEqual(result[0], "Windows")
        self.assertEqual(result[4], "120.0.0.0")
        self.assertEqual(
            result._fields,
            ("os_name", "os_version", "device_model", "app_name", "app_version"),
        )

    def test_result_attributes_and_defaults(self):
        result = parse(ANDROID_PIXEL)
        self.assertEqual(result.os_name, "Android")
        self.assertEqual(result.os_version, "14")
        self.assertEqual(result.device_model, "Pixel 8")
        self.assertEqual(result.app_name, "Chrome")
        self.assertEqual(result.app_version, "120.0.6099.144")
        # All fields default to "".
        self.assertEqual(Result(), EMPTY)
        self.assertEqual(tuple(Result()), ("", "", "", "", ""))


class TestAdversarialRegressions(unittest.TestCase):
    """Regression tests from adversarial review (correctness, crash/DoS)."""

    def test_macos_firefox_semicolon_version(self):
        ua = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) "
              "Gecko/20100101 Firefox/121.0")
        self.assertEqual(parse(ua), Result("macOS", "10.15", "", "Firefox", "121.0"))

    def test_edgios_with_version_token(self):
        ua = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 "
              "Mobile/15E148 Safari/604.1 EdgiOS/120.0.2.0")
        self.assertEqual(parse(ua), Result("iOS", "17.2", "iPhone", "Microsoft Edge", "120.0.2.0"))

    def test_opios_opera(self):
        ua = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 "
              "Mobile/15E148 Safari/604.1 OPiOS/110.0.0.0")
        self.assertEqual(parse(ua), Result("iOS", "17.2", "iPhone", "Opera", "110.0.0.0"))

    def test_model_first_android_app_parens_by_brand(self):
        cases = [
            ("SomeApp/10.4.0 (Xiaomi 2201123G; Android 13; en)",
             Result("Android", "13", "Xiaomi 2201123G", "SomeApp", "10.4.0")),
            ("SomeApp/10.4.0 (LGE LG-H930; Android 9; en)",
             Result("Android", "9", "LGE LG-H930", "SomeApp", "10.4.0")),
            ("SomeApp/10.21.1 (XT2141-1; Android 11; motorola; XT2141-1)",
             Result("Android", "11", "XT2141-1", "SomeApp", "10.21.1")),
        ]
        for ua, expected in cases:
            with self.subTest(ua=ua):
                self.assertEqual(parse(ua), expected)

    def test_android_reduced_placeholder_and_skip_segments(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.6099.144 Mobile Safari/537.36"),
            Result("Android", "10", "", "Chrome", "120.0.6099.144"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Android 14; Mobile; en-US; rv:121.0) Gecko/121.0 Firefox/121.0"),
            Result("Android", "14", "", "Firefox", "121.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Linux; Android 13; Mobile; en-US; Build/TP1A.220624.014; "
                  "SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
                  "Mobile Safari/537.36"),
            Result("Android", "13", "SM-G998B", "Chrome", "120.0.0.0"),
        )

    def test_ios_os_marker_and_safari_without_version(self):
        self.assertEqual(
            parse("Mozilla/5.0 (iPhone; OS 17_2 like Mac OS X) AppleWebKit/605.1.15 "
                  "(KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1"),
            Result("iOS", "17.2", "iPhone", "Safari", "17.2"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
                  "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Safari/604.1"),
            Result("iOS", "17.2", "iPhone", "Safari", ""),
        )

    def test_x11_and_cros_variants(self):
        self.assertEqual(
            parse("Mozilla/5.0 (X11; FreeBSD amd64; rv:124.0) Gecko/20100101 Firefox/124.0"),
            Result("FreeBSD", "", "", "Firefox", "124.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (CrOS aarch64 14541.0.0) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.6367.91 Safari/537.36"),
            Result("ChromeOS", "14541.0.0", "", "Chrome", "124.0.6367.91"),
        )

    def test_android_emulator_mapping(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Linux; Android 14; sdk_gphone64_arm64 Build/UP1A.231005.007) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"),
            Result("Android", "14", "Android Emulator", "Chrome", "120.0.0.0"),
        )

    def test_generic_app_edges(self):
        self.assertEqual(
            parse("Some App/10.0 (iPhone; iOS 17_2; en_US)"),
            Result("iOS", "17.2", "iPhone", "Some App", "10.0"),
        )
        self.assertEqual(
            parse("SomeApp/1.2.3;456 (Linux; Android 13; SM-G998B)"),
            Result("Android", "13", "SM-G998B", "SomeApp", "1.2.3"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 Chrome/120.0.0.0 Safari/537.36"),
            Result("", "", "", "Chrome", "120.0.0.0"),
        )

    def test_windows_nt_62_mapping(self):
        ua = WIN_CHROME.replace("Windows NT 10.0", "Windows NT 6.2")
        self.assertEqual(parse(ua).os_version, "8")

    def test_evil_subclasses_never_raise(self):
        class EvilStr(str):
            def __str__(self):
                raise ValueError("evil")

        class EvilBytes(bytes):
            def decode(self, *a, **k):
                raise ValueError("evil")

        class FakeStr:
            @property
            def __class__(self):
                return str

            def __str__(self):
                raise ValueError("evil")

        self.assertEqual(parse(EvilStr("curl/1.0")).app_name, "curl")
        self.assertEqual(parse(EvilBytes(b"curl/1.0")).app_name, "curl")
        self.assertEqual(parse(FakeStr()), EMPTY)

    def test_huge_ua_parsed_but_not_cached(self):
        clear_cache()
        huge = WIN_CHROME + " " + "X" * 5000
        self.assertEqual(parse(huge).app_name, "Chrome")
        self.assertEqual(cache_size(), 0)

    def test_cache_cap_wholesale_clear_bounds_size(self):
        clear_cache()
        for i in range(9000):
            parse(WIN_CHROME.replace("120.0.0.0", f"120.{i}.0.0"))
        self.assertLessEqual(cache_size(), 8192)
        self.assertEqual(parse(WIN_CHROME).app_name, "Chrome")

    def test_concurrent_parse_consistent(self):
        from concurrent.futures import ThreadPoolExecutor

        uas = [WIN_CHROME, ANDROID_PIXEL, IPHONE_SAFARI]
        expected = [parse(u) for u in uas]
        batch = uas * 100
        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(parse, batch))
        for ua, result in zip(batch, results):
            self.assertEqual(result, expected[uas.index(ua)])


class TestCoverageBranches(unittest.TestCase):
    """Branch-coverage tests measured against the parser (see coverage run)."""

    def setUp(self):
        clear_cache()

    def test_result_property_aliases(self):
        r = parse(WIN_CHROME)
        self.assertEqual((r.os, r.device, r.app, r.browser),
                         ("Windows", "", "Chrome", "Chrome"))
        r = parse(ANDROID_PIXEL)
        self.assertEqual((r.os, r.device, r.app, r.browser),
                         ("Android", "Pixel 8", "Chrome", "Chrome"))

    def test_android_reduced_no_model(self):
        ua = ("Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
        self.assertEqual(parse(ua), Result("Android", "14", "", "Chrome", "120.0.0.0"))

    def test_android_model_first_without_semicolon(self):
        ua = "SomeApp/10.21.1 (SM-G998B Android 13; samsung; SM-G998B)"
        self.assertEqual(parse(ua), Result("Android", "13", "SM-G998B", "SomeApp", "10.21.1"))

    def test_android_dalvik_u_prefix(self):
        ua = "SomeApp/2.23.0 (U; Android 13; Pixel 8)"
        self.assertEqual(parse(ua), Result("Android", "13", "Pixel 8", "SomeApp", "2.23.0"))

    def test_iphone_app_without_os_marker(self):
        ua = "SomeApp/12.34.0.1 (iPhone; en_US)"
        self.assertEqual(parse(ua), Result("iOS", "", "iPhone", "SomeApp", "12.34.0.1"))

    def test_linux_and_android_without_space_token(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0"),
            Result("Linux", "", "", "Firefox", "122.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Android; Pixel 8) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"),
            Result("Android", "", "", "Chrome", "120.0.0.0"),
        )

    def test_legacy_edgehtml_token(self):
        self.assertEqual(
            parse(WIN_CHROME + " Edge/18.18362"),
            Result("Windows", "10", "", "Microsoft Edge", "18.18362"),
        )

    def test_x11_ubuntu_embedded_linux(self):
        ua = ("Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:124.0) "
              "Gecko/20100101 Firefox/124.0")
        self.assertEqual(parse(ua), Result("Linux", "", "", "Firefox", "124.0"))

    def test_windows_spelled_out_version(self):
        ua = "Mozilla/4.0 (Windows 98; Win 9x 4.90) Gecko/20100101 Firefox/52.0"
        self.assertEqual(parse(ua), Result("Windows", "98", "", "Firefox", "52.0"))

    def test_windows_bare_segments(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Windows; U; Windows NT 6.1; Win64; x64; rv:13.0) "
                  "Gecko/20100101 Firefox/13.0"),
            Result("Windows", "7", "", "Firefox", "13.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Windows; U) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"),
            Result("Windows", "", "", "Chrome", "120.0.0.0"),
        )

    def test_macos_osx_fallback_and_mach_o(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Macintosh; OS X 10.10.2) AppleWebKit/600.1.3 "
                  "(KHTML, like Gecko) Version/8.0 Safari/600.1.3"),
            Result("macOS", "10.10.2", "", "Safari", "8.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Macintosh; Intel Mac OS X Mach-O) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
            Result("macOS", "", "", "Chrome", "120.0.0.0"),
        )

    def test_ios_marker_variants(self):
        for ua in (
            "Mozilla/5.0 (iPhone; CPU iPhone OS  17_2 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (iPhone; CPU iPhone 17_2 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
        ):
            with self.subTest(ua=ua):
                self.assertEqual(parse(ua), Result("iOS", "17.2", "iPhone", "Safari", "17.2"))

    def test_version_token_nondigit_endings(self):
        self.assertEqual(
            parse("SomeApp/1.2.3-beta (Linux; Android 13; SM-G998B)"),
            Result("Android", "13", "SM-G998B", "SomeApp", "1.2.3"),
        )
        self.assertEqual(
            parse("SomeApp/1.2.3;beta (iPhone; iOS 17_2)"),
            Result("iOS", "17.2", "iPhone", "SomeApp", "1.2.3"),
        )
        self.assertEqual(parse("curl/8.4.0)"), Result("", "", "", "curl", "8.4.0"))

    def test_edg_lookalike_and_truncated(self):
        self.assertEqual(
            parse(WIN_CHROME + " EdgX/9.9 OPR/106.0.0.0"),
            Result("Windows", "10", "", "Opera", "106.0.0.0"),
        )
        self.assertEqual(parse(WIN_CHROME + " Edg").app_name, "Chrome")
        self.assertEqual(parse(IPHONE_SAFARI + " EdgX/9.9").app_name, "Safari")

    def test_trailing_tokens_after_browser(self):
        self.assertEqual(parse(ANDROID_PIXEL + " FooBar/1.0").app_name, "Chrome")
        self.assertEqual(
            parse(WIN_CHROME + " SamsungBrowser/23.0"),
            Result("Windows", "10", "", "Samsung Internet", "23.0"),
        )

    def test_generic_app_space_form(self):
        self.assertEqual(
            parse("MyApp 1.2.3 (iPhone; iOS 17_2; en_US)"),
            Result("iOS", "17.2", "iPhone", "MyApp", "1.2.3"),
        )
        self.assertEqual(parse("MyApp 1.2.3"), Result("", "", "", "MyApp", "1.2.3"))
        self.assertEqual(parse("curl"), EMPTY)

    def test_mozilla_unclosed_and_empty_parens(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Windows NT 10.0; Win64; x64"),
            Result("Windows", "10", "", "", ""),
        )
        self.assertEqual(
            parse("Mozilla/5.0 () AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"),
            Result("", "", "", "Chrome", "120.0.0.0"),
        )

    def test_android_skip_loop_variants(self):
        self.assertEqual(
            parse("Mozilla/5.0 (Linux; Android 13; en_US; Mobile; Build/TP1A.1; "
                  "rv:121.0; SM-G998B) Gecko/121.0 Firefox/121.0"),
            Result("Android", "13", "SM-G998B", "Firefox", "121.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Linux; Android 14;Pixel 8) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"),
            Result("Android", "14", "Pixel 8", "Chrome", "120.0.0.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (Linux; Android 13; en_US;SM-G998B) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"),
            Result("Android", "13", "SM-G998B", "Chrome", "120.0.0.0"),
        )

    def test_x11_u_segment_and_embedded_cros(self):
        self.assertEqual(
            parse("Mozilla/5.0 (X11; U; FreeBSD amd64; rv:124.0) Gecko/20100101 Firefox/124.0"),
            Result("FreeBSD", "", "", "Firefox", "124.0"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (X11; U; CrOS x86_64 14541.0.0) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.6367.91 Safari/537.36"),
            Result("ChromeOS", "14541.0.0", "", "Chrome", "124.0.6367.91"),
        )
        self.assertEqual(
            parse("Mozilla/5.0 (X11; ) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"),
            Result("", "", "", "Chrome", "120.0.0.0"),
        )

    def test_windows_nt_mapping_table(self):
        for nt, expected in (("6.4", "10"), ("6.2", "8"), ("6.0", "Vista"),
                             ("5.2", "XP"), ("5.0", "2000"), ("4.0", "NT 4.0")):
            with self.subTest(nt=nt):
                ua = WIN_CHROME.replace("Windows NT 10.0", f"Windows NT {nt}")
                self.assertEqual(parse(ua).os_version, expected)

    def test_platform_fallthrough_to_android(self):
        for first in ("MSM", "iDroid", "Cobalt", "WinCE"):
            ua = f"SomeApp/2.0 ({first}; U; Android 13; Pixel 8)"
            with self.subTest(first=first):
                self.assertEqual(
                    parse(ua), Result("Android", "13", "Pixel 8", "SomeApp", "2.0"))

    def test_windows_phone_legacy(self):
        ua = ("Mozilla/5.0 (Windows Phone 10.0; Android 4.2.1; NOKIA; Lumia 950) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/42.0.2311.135 "
              "Mobile Safari/537.36")
        self.assertEqual(
            parse(ua), Result("Windows Phone", "10.0", "", "Chrome", "42.0.2311.135"))

    def test_android_leading_semicolon_platform(self):
        ua = "SomeApp/2.23.0 (; Android 13; Pixel 8)"
        self.assertEqual(parse(ua), Result("Android", "13", "Pixel 8", "SomeApp", "2.23.0"))

    def test_threaded_cache_bounds(self):
        from concurrent.futures import ThreadPoolExecutor

        def work(n):
            for i in range(300):
                parse(WIN_CHROME.replace("120.0.0.0", f"120.{n}.{i}.0"))
            return parse(WIN_CHROME).app_name

        with ThreadPoolExecutor(max_workers=8) as ex:
            self.assertEqual(list(ex.map(work, range(8))), ["Chrome"] * 8)
        self.assertLessEqual(cache_size(), 8192 + 8)
        huge = WIN_CHROME + " " + "X" * 5000
        self.assertIsNot(parse(huge), parse(huge))  # >~4 KiB never retained

    def test_leading_whitespace_and_paren_padding(self):
        self.assertEqual(parse("   " + WIN_CHROME).app_name, "Chrome")
        self.assertEqual(parse("\t" + WIN_CHROME + "  ").app_name, "Chrome")
        self.assertEqual(parse(b"  " + WIN_CHROME.encode()).app_name, "Chrome")
        self.assertEqual(
            parse(WIN_CHROME.replace("(Windows NT", "( Windows NT")),
            Result("Windows", "10", "", "Chrome", "120.0.0.0"),
        )


class TestDifferentialPaths(unittest.TestCase):
    """Fast paths in _parse_uncached must agree with the generic helpers.

    Exercising _parse_uncached directly also ensures the blanket
    ``except Exception -> EMPTY`` in parse() cannot mask parser bugs.
    """

    def setUp(self):
        clear_cache()

    def test_parse_uncached_direct_matches_parse(self):
        from smoluaparser import _parse_uncached

        corpus = [
            WIN_CHROME, ANDROID_PIXEL, IPHONE_SAFARI,
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0",
            "Mozilla/5.0 (Linux; U; Android 13; en_US; SM-G998B Build/TP1A; wv) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:124.0) Gecko/20100101 Firefox/124.0",
            "SomeApp/1.2.3 (iPhone; iOS 17_2; en_US)",
            "curl/8.4.0", "", "garbage", "Mozilla/5.0 (Windows NT 10.0",
            "Mozilla/5.0 () Chrome/120.0.0.0",
        ]
        for ua in corpus:
            with self.subTest(ua=ua[:60]):
                self.assertEqual(_parse_uncached(ua), parse(ua))

    def test_fast_path_agrees_with_generic_platform(self):
        from smoluaparser import _platform

        corpus = [
            WIN_CHROME,
            "Mozilla/5.0 (Windows NT 6.1; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0",
            IPHONE_SAFARI,
            "Mozilla/5.0 (iPad; CPU OS 16_6 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
            ANDROID_PIXEL,
            "Mozilla/5.0 (Linux; Android 13; SM-S918B Build/UP1A) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Mozilla/5.0 (Android 13; Mobile; SM-G991B; rv:124.0) Gecko/124.0 Firefox/124.0",
            "Mozilla/5.0 (Linux; U; Android 13; en_US; SM-G998B Build/TP1A; wv) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.6367.91 Safari/537.36",
            "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.6367.91 Safari/537.36",
        ]
        for ua in corpus:
            with self.subTest(ua=ua[:60]):
                seg = ua[ua.index("(") + 1:ua.index(")")]
                result = parse(ua)
                self.assertEqual(
                    (result.os_name, result.os_version, result.device_model),
                    _platform(seg),
                )

    def test_unknown_a_platform_is_not_android(self):
        self.assertEqual(
            parse("Mozilla/5.0 (AIX; IBM RS/6000) Gecko/20100101 Firefox/124.0"),
            Result("", "", "", "Firefox", "124.0"),
        )

    def test_macos_x_segment_without_macintosh_prefix(self):
        self.assertEqual(
            parse("Mozilla/5.0 (MacOS X 10.10.2; Intel) AppleWebKit/600.1.3 "
                  "(KHTML, like Gecko) Version/8.0 Safari/600.1.3"),
            Result("macOS", "10.10.2", "", "Safari", "8.0"),
        )

    def test_ios_version_is_not_x_from_like_mac_os_x(self):
        self.assertEqual(
            parse("Mozilla/5.0 (iPhone; U; CPU like Mac OS X; en) AppleWebKit/605.1.15 "
                  "(KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1"),
            Result("iOS", "", "iPhone", "Safari", "17.2"),
        )

    def test_generic_app_space_inside_parens_is_not_version(self):
        self.assertEqual(parse("Foo(bar baz)"), Result("", "", "", "Foo", ""))

    def test_windows_phone_os_prefix_stripped(self):
        ua = ("Mozilla/5.0 (Windows Phone OS 7.5; Trident/3.1; IEMobile/9.0; HTC; Titan) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
        self.assertEqual(parse(ua).os_version, "7.5")

    def test_truncated_mozilla_fast_path_agrees_with_generic(self):
        from smoluaparser import _mozilla_app, _parse_uncached, _platform

        def slow(ua):
            o = ua.find("(")
            if o == -1:
                app, ver = _mozilla_app(ua, 0, "")
                return Result("", "", "", app, ver)
            cl = ua.find(")", o)
            os_name, os_ver, dev = _platform(ua[o + 1:] if cl == -1 else ua[o + 1:cl])
            if cl == -1:
                return Result(os_name, os_ver, dev, "", "")
            app, ver = _mozilla_app(ua, cl + 1, os_name)
            return Result(os_name, os_ver, dev, app, ver)

        for sample in (WIN_CHROME, ANDROID_PIXEL, IPHONE_SAFARI):
            for i in range(13, len(sample) + 1):
                trunc = sample[:i]
                with self.subTest(trunc=trunc):
                    self.assertEqual(_parse_uncached(trunc), slow(trunc))


    def test_windows_phone_bare_segment_version_empty(self):
        ua = ("Mozilla/5.0 (Windows Phone; U) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        self.assertEqual(parse(ua).os_version, "")

    def test_bracketed_okhttp_token(self):
        self.assertEqual(parse("[okhttp]/4.9.0").app_name, "OkHttp")


if __name__ == "__main__":
    unittest.main()
