import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock

from notifier import cli, messages, ratelimit, transport
from notifier import nightly
from notifier.digest import send_digest


class MessageTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        patcher = mock.patch.object(messages, "DEADLETTER_PATH", os.path.join(self.d.name, "dl.jsonl"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_validation(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for recipient, text in (("nope", "hi"), ("a@x.com", ""), ("a@x.com", "y" * 501)):
                with self.assertRaises(ValueError):
                    messages.send(recipient, text)
            deliver.assert_not_called()

    def test_failure_is_dead_lettered(self):
        with mock.patch.object(transport, "deliver", side_effect=transport.TransportError):
            self.assertFalse(messages.send("a@x.com", "hi"))
        with open(messages.DEADLETTER_PATH, encoding="utf-8") as f:
            self.assertEqual(json.loads(f.read()), {"recipient": "a@x.com", "text": "hi"})

    def test_digest_sends_each_section(self):
        with mock.patch.object(transport, "deliver") as deliver:
            self.assertEqual(send_digest("a@x.com", ["one", "two", "three"]), 3)
        self.assertEqual(deliver.call_count, 3)

    def test_cli_exit_codes(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(transport, "deliver"), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(cli.main(["notify", "cli@x.com", "hi"]), 0)
            self.assertEqual(cli.main(["notify", "bad", "hi"]), 2)


class RateLimitTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.dl = os.path.join(self.d.name, "dl.jsonl")
        self.now = 1000.0
        for patcher in (
            mock.patch.object(messages, "DEADLETTER_PATH", self.dl),
            mock.patch.object(ratelimit, "_clock", lambda: self.now),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        ratelimit.reset()
        self.addCleanup(ratelimit.reset)

    def notify(self, recipient="a@x.com", text="hi"):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = cli.main(["notify", recipient, text])
        return code, err.getvalue()

    def deadletters(self):
        if not os.path.exists(self.dl):
            return []
        with open(self.dl, encoding="utf-8") as f:
            return f.read().splitlines()

    def test_sixth_in_window_refused_then_window_slides(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for i in range(5):
                self.now = 1000.0 + i * 10  # attempts at 1000, 1010, ..., 1040
                self.assertEqual(self.notify()[0], 0)
            self.now = 1059.0
            code, err = self.notify()
            self.assertEqual(code, 3)
            self.assertIn("rate limited", err)
            self.assertEqual(deliver.call_count, 5)
            self.assertEqual(self.deadletters(), [])
            self.now = 1059.9  # oldest (1000) is 59.9s old: still counted
            self.assertEqual(self.notify()[0], 3)
            self.now = 1060.0  # oldest is exactly 60s old: no longer counted
            self.assertEqual(self.notify()[0], 0)
            self.assertEqual(deliver.call_count, 6)

    def test_per_recipient_and_case_insensitive(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for _ in range(5):
                self.assertEqual(self.notify("A@x.com")[0], 0)
            self.assertEqual(self.notify("a@x.com")[0], 3)
            self.assertEqual(self.notify("A@X.COM")[0], 3)
            self.assertEqual(self.notify("b@x.com")[0], 0)
            self.assertEqual(deliver.call_count, 6)

    def test_dead_lettered_count_refused_and_invalid_do_not(self):
        with mock.patch.object(transport, "deliver", side_effect=transport.TransportError) as deliver:
            for _ in range(5):
                self.assertEqual(self.notify()[0], 1)
            self.assertEqual(len(self.deadletters()), 5)
            self.assertEqual(self.notify()[0], 3)
            self.assertEqual(deliver.call_count, 5)
            self.assertEqual(len(self.deadletters()), 5)
        # Invalid input and refused attempts do not count: after the window only 5 are allowed.
        with mock.patch.object(transport, "deliver") as deliver:
            self.now += 60
            for _ in range(3):
                self.assertEqual(self.notify("c@x.com", "")[0], 2)
                self.assertEqual(self.notify("bad", "hi")[0], 2)
            for _ in range(5):
                self.assertEqual(self.notify("c@x.com")[0], 0)
            self.assertEqual(self.notify("c@x.com")[0], 3)
            self.assertEqual(deliver.call_count, 5)

    def test_digests_never_refused(self):
        sections = [f"s{i}" for i in range(8)]
        with mock.patch.object(transport, "deliver") as deliver:
            self.assertEqual(send_digest("a@x.com", sections), 8)
            for _ in range(5):
                self.notify()
            self.assertEqual(self.notify()[0], 3)
            self.assertEqual(send_digest("a@x.com", sections), 8)
            result = nightly.run({"a@x.com": sections, "b@x.com": sections})
            self.assertEqual(result, {"a@x.com": 8, "b@x.com": 8})
            self.assertEqual(deliver.call_count, 8 + 5 + 8 + 16)


if __name__ == "__main__":
    unittest.main()
