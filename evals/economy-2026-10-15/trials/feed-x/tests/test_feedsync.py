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


def seq_opener(*outcomes):
    """Opener yielding each outcome in turn: an exception is raised, bytes returned."""
    calls = []
    it = iter(outcomes)

    def opener(url, timeout):
        calls.append(url)
        out = next(it)
        if isinstance(out, Exception):
            raise out
        return Resp(out)

    opener.calls = calls
    return opener


def run_sync(argv, opener):
    sleeps = []
    with mock.patch("sys.stdout", new_callable=io.StringIO) as out, mock.patch(
        "sys.stderr", new_callable=io.StringIO
    ) as err:
        code = cli.main(argv, opener=opener, sleep=sleeps.append)
    return code, out.getvalue(), err.getvalue(), sleeps


class SyncRetryTests(unittest.TestCase):
    def test_503_503_200_succeeds_on_third_attempt(self):
        op = seq_opener(http_error(503), http_error(503), b"abc")
        code, out, err, sleeps = run_sync(["sync", "http://x"], op)
        self.assertEqual((code, out, err), (0, "OK http://x 3\n", ""))
        self.assertEqual((len(op.calls), sleeps), (3, [1.0, 2.0]))

    def test_persistent_503_stops_after_three_attempts(self):
        op = seq_opener(*[http_error(503)] * 5)
        code, out, err, sleeps = run_sync(["sync", "http://x"], op)
        self.assertEqual(code, 1)
        self.assertEqual(err, "FAIL http://x: HTTP 503\n")
        self.assertEqual((len(op.calls), sleeps), (3, [1.0, 2.0]))

    def test_network_error_then_success(self):
        op = seq_opener(urllib.error.URLError("boom"), TimeoutError("t"), b"ab")
        code, out, _, sleeps = run_sync(["sync", "http://x"], op)
        self.assertEqual((code, out), (0, "OK http://x 2\n"))
        self.assertEqual((len(op.calls), sleeps), (3, [1.0, 2.0]))

    def test_urls_retried_independently(self):
        op = seq_opener(http_error(503), b"a", b"bb")
        code, out, _, sleeps = run_sync(["sync", "http://a", "http://b"], op)
        self.assertEqual((code, out), (0, "OK http://a 1\nOK http://b 2\n"))
        self.assertEqual((op.calls, sleeps), (["http://a", "http://a", "http://b"], [1.0]))

    def test_4xx_attempted_once(self):
        op = seq_opener(http_error(404), b"unused")
        code, _, err, sleeps = run_sync(["sync", "http://x"], op)
        self.assertEqual(code, 1)
        self.assertEqual(err, "FAIL http://x: HTTP 404\n")
        self.assertEqual((len(op.calls), sleeps), (1, []))

    def test_unsupported_scheme_makes_no_network_call(self):
        op = seq_opener(b"unused")
        code, _, err, sleeps = run_sync(["sync", "ftp://x/feed"], op)
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("FAIL ftp://x/feed: unsupported scheme"))
        self.assertEqual((len(op.calls), sleeps), (0, []))

    def test_oversized_attempted_once(self):
        op = seq_opener(b"a" * 1_048_577, b"unused")
        code, _, err, sleeps = run_sync(["sync", "http://x"], op)
        self.assertEqual(code, 1)
        self.assertEqual(err, "FAIL http://x: response too large\n")
        self.assertEqual((len(op.calls), sleeps), (1, []))


class SchedulerUnchangedTests(unittest.TestCase):
    def test_persistent_503_still_three_attempts(self):
        calls, sleeps = [], []
        def opener(url, timeout):
            calls.append(url)
            raise http_error(503)
        with self.assertRaises(FetchError):
            run_with_retries("http://x", opener=opener, sleep=sleeps.append)
        self.assertEqual((len(calls), sleeps), (3, [1.0, 2.0]))


if __name__ == "__main__":
    unittest.main()
