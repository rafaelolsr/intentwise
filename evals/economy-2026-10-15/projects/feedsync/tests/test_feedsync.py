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


if __name__ == "__main__":
    unittest.main()
