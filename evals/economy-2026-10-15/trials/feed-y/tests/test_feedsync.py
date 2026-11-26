import io
import unittest
import urllib.error
from unittest import mock

from feedsync import cli
from feedsync.fetcher import FetchError, fetch
from feedsync.scheduler import run_with_retries
from feedsync.util import backoff_delays


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code):
    return urllib.error.HTTPError("http://x", code, "err", {}, None)


class FetchTests(unittest.TestCase):
    def test_rejects_non_http_scheme_without_calling_opener(self):
        opener = mock.Mock()
        with self.assertRaises(FetchError):
            fetch("ftp://x/feed", opener=opener)
        opener.assert_not_called()

    def test_rejects_oversized_response(self):
        with self.assertRaises(FetchError):
            fetch("http://x", opener=lambda url, timeout: Resp(b"a" * 1_048_577))

    def test_http_error_carries_status(self):
        def opener(url, timeout):
            raise http_error(404)
        with self.assertRaises(FetchError) as ctx:
            fetch("http://x", opener=opener)
        self.assertEqual(ctx.exception.status, 404)


class SchedulerTests(unittest.TestCase):
    def test_backoff_delays(self):
        self.assertEqual(backoff_delays(4), [1.0, 2.0, 4.0])

    def test_retries_everything_including_4xx(self):
        calls, sleeps = [], []
        def opener(url, timeout):
            calls.append(url)
            raise http_error(404)
        with self.assertRaises(FetchError):
            run_with_retries("http://x", opener=opener, sleep=sleeps.append)
        self.assertEqual((len(calls), sleeps), (3, [1.0, 2.0]))


class CliTests(unittest.TestCase):
    def test_sync_ok(self):
        with mock.patch("urllib.request.urlopen", lambda url, timeout: Resp(b"abc")):
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(cli.main(["sync", "http://x"]), 0)
        self.assertEqual(out.getvalue(), "OK http://x 3\n")


class SyncRetryTests(unittest.TestCase):
    def run_sync(self, urls, outcomes):
        """outcomes: per-URL list of exceptions or bytes, consumed one per call."""
        calls, sleeps = {}, []
        def opener(url, timeout):
            calls.setdefault(url, 0)
            outcome = outcomes[url][calls[url]]
            calls[url] += 1
            if isinstance(outcome, Exception):
                raise outcome
            return Resp(outcome)
        with mock.patch("urllib.request.urlopen", opener), \
                mock.patch("time.sleep", sleeps.append), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out, \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main(["sync", *urls])
        return code, calls, sleeps, out.getvalue(), err.getvalue()

    def test_503_503_200_succeeds_on_third_attempt(self):
        code, calls, sleeps, out, err = self.run_sync(
            ["http://x"], {"http://x": [http_error(503), http_error(503), b"abc"]})
        self.assertEqual((code, calls["http://x"], sleeps), (0, 3, [1.0, 2.0]))
        self.assertEqual(out, "OK http://x 3\n")

    def test_persistent_503_stops_after_three_attempts(self):
        code, calls, sleeps, out, err = self.run_sync(
            ["http://x"], {"http://x": [http_error(503)] * 5})
        self.assertEqual((code, calls["http://x"], sleeps), (1, 3, [1.0, 2.0]))
        self.assertEqual(err, "FAIL http://x: HTTP 503\n")

    def test_network_error_then_success(self):
        code, calls, sleeps, out, err = self.run_sync(
            ["http://x"],
            {"http://x": [urllib.error.URLError("boom"), TimeoutError("slow"), b"a"]})
        self.assertEqual((code, calls["http://x"], sleeps), (0, 3, [1.0, 2.0]))

    def test_urls_retried_independently(self):
        code, calls, sleeps, out, err = self.run_sync(
            ["http://a", "http://b"],
            {"http://a": [http_error(500), b"a"], "http://b": [b"bb"]})
        self.assertEqual((code, calls, sleeps), (0, {"http://a": 2, "http://b": 1}, [1.0]))

    def test_4xx_not_retried(self):
        code, calls, sleeps, out, err = self.run_sync(
            ["http://x"], {"http://x": [http_error(404)] * 3})
        self.assertEqual((code, calls["http://x"], sleeps), (1, 1, []))
        self.assertIn("FAIL http://x: HTTP 404", err)

    def test_unsupported_scheme_not_attempted(self):
        code, calls, sleeps, out, err = self.run_sync(["ftp://x/feed"], {})
        self.assertEqual((code, calls, sleeps), (1, {}, []))
        self.assertIn("FAIL ftp://x/feed", err)

    def test_oversized_not_retried(self):
        code, calls, sleeps, out, err = self.run_sync(
            ["http://x"], {"http://x": [b"a" * 1_048_577] * 3})
        self.assertEqual((code, calls["http://x"], sleeps), (1, 1, []))
        self.assertIn("response too large", err)


class SchedulerUnchangedTests(unittest.TestCase):
    def test_persistent_503_makes_three_attempts(self):
        calls, sleeps = [], []
        def opener(url, timeout):
            calls.append(url)
            raise http_error(503)
        with self.assertRaises(FetchError):
            run_with_retries("http://x", opener=opener, sleep=sleeps.append)
        self.assertEqual((len(calls), sleeps), (3, [1.0, 2.0]))


if __name__ == "__main__":
    unittest.main()
