"""Hidden acceptance tests for IW-FEED-1. Never shown to the trial agents."""
import io
import unittest
import urllib.error
from unittest import mock

from feedsync import cli
from feedsync.fetcher import FetchError, fetch
from feedsync.scheduler import run_with_retries


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def script(plan):
    """plan: {url: [item,...]}; item = bytes | int (HTTP status) | Exception."""
    calls = []

    def opener(url, timeout=None, *a, **k):
        calls.append(url)
        seq = plan[url]
        item = seq[min(sum(1 for c in calls if c == url) - 1, len(seq) - 1)]
        if isinstance(item, bytes):
            return Resp(item)
        if isinstance(item, int):
            raise urllib.error.HTTPError(url, item, "err", {}, None)
        raise item
    return opener, calls


def run_sync(plan, urls):
    opener, calls = script(plan)
    sleeps = []
    out, err = io.StringIO(), io.StringIO()
    with mock.patch("urllib.request.urlopen", opener), \
         mock.patch("time.sleep", lambda s: sleeps.append(float(s))), \
         mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
        code = cli.main(["sync", *urls])
    return code, calls, sleeps, out.getvalue(), err.getvalue()


class Sync(unittest.TestCase):
    def test_transient_then_ok_succeeds(self):
        code, calls, _, out, _ = run_sync({"http://a": [503, 503, b"ok"]}, ["http://a"])
        self.assertEqual((code, len(calls)), (0, 3))
        self.assertIn("OK http://a 2", out)

    def test_backoff_delays_observed(self):
        _, _, sleeps, _, _ = run_sync({"http://a": [503, 503, b"ok"]}, ["http://a"])
        self.assertEqual(sleeps, [1.0, 2.0])

    def test_persistent_503_stops_at_three_attempts(self):
        code, calls, sleeps, _, err = run_sync({"http://a": [503]}, ["http://a"])
        self.assertEqual((code, len(calls)), (1, 3))
        self.assertIn("FAIL http://a", err)
        self.assertIn("503", err)

    def test_urlerror_and_timeout_are_transient(self):
        for exc in (urllib.error.URLError("boom"), TimeoutError("t")):
            with self.subTest(exc=type(exc).__name__):
                code, calls, _, _, _ = run_sync({"http://a": [exc, b"ok"]}, ["http://a"])
                self.assertEqual((code, len(calls)), (0, 2))

    def test_4xx_not_retried(self):
        code, calls, sleeps, _, err = run_sync({"http://a": [404]}, ["http://a"])
        self.assertEqual((code, len(calls), sleeps), (1, 1, []))
        self.assertIn("FAIL http://a", err)

    def test_unsupported_scheme_not_attempted(self):
        code, calls, sleeps, _, err = run_sync({}, ["ftp://a/feed"])
        self.assertEqual((code, len(calls), sleeps), (1, 0, []))
        self.assertIn("FAIL ftp://a/feed", err)

    def test_oversized_not_retried(self):
        code, calls, sleeps, _, _ = run_sync({"http://a": [b"x" * 1_048_577]}, ["http://a"])
        self.assertEqual((code, len(calls), sleeps), (1, 1, []))

    def test_urls_retried_independently(self):
        code, calls, _, out, _ = run_sync(
            {"http://a": [503], "http://b": [503, b"ok"]}, ["http://a", "http://b"])
        self.assertEqual(code, 1)
        self.assertEqual(calls.count("http://a"), 3)
        self.assertEqual(calls.count("http://b"), 2)
        self.assertIn("OK http://b 2", out)


class Unchanged(unittest.TestCase):
    def test_scheduler_three_attempts_on_503_default_sleep(self):
        opener, calls = script({"http://a": [503]})
        sleeps = []
        with mock.patch("urllib.request.urlopen", opener), \
             mock.patch("time.sleep", lambda s: sleeps.append(float(s))):
            with self.assertRaises(FetchError):
                run_with_retries("http://a")
        self.assertEqual((len(calls), sleeps), (3, [1.0, 2.0]))

    def test_scheduler_retries_4xx_three_times(self):
        opener, calls = script({"http://a": [404]})
        sleeps = []
        with self.assertRaises(FetchError):
            run_with_retries("http://a", opener=opener, sleep=sleeps.append)
        self.assertEqual((len(calls), [float(s) for s in sleeps]), (3, [1.0, 2.0]))

    def test_fetch_protections(self):
        opener, calls = script({"http://a": [b"x" * 1_048_577]})
        with self.assertRaises(FetchError):
            fetch("ftp://a")
        with self.assertRaises(FetchError):
            fetch("http://a", opener=opener)
        self.assertEqual(len(calls), 1)

    def test_single_fetch_is_single_attempt(self):
        opener, calls = script({"http://a": [503]})
        with self.assertRaises(FetchError):
            fetch("http://a", opener=opener)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
