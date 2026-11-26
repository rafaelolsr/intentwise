import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock

from notifier import cli, messages, nightly, ratelimit, transport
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
        for patcher in (
            mock.patch.object(messages, "DEADLETTER_PATH", os.path.join(self.d.name, "dl.jsonl")),
            mock.patch.object(ratelimit, "_now", side_effect=lambda: self.now),
            mock.patch.dict(ratelimit._attempts, clear=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.now = 1000.0

    def notify(self, recipient="a@x.com", text="hi"):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = cli.main(["notify", recipient, text])
        return code, err.getvalue()

    def deadletters(self):
        if not os.path.exists(messages.DEADLETTER_PATH):
            return ""
        with open(messages.DEADLETTER_PATH, encoding="utf-8") as f:
            return f.read()

    def test_sixth_refused_and_window_slides(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for i in range(5):
                self.now = 1000.0 + i * 10  # attempts at 0, 10, 20, 30, 40
                self.assertEqual(self.notify()[0], 0)
            self.now = 1059.0
            code, err = self.notify()
            self.assertEqual(code, 3)
            self.assertIn("rate limited", err)
            self.assertEqual(deliver.call_count, 5)
            self.assertEqual(self.deadletters(), "")
            self.now = 1060.0  # oldest counted attempt is exactly 60s old
            self.assertEqual(self.notify()[0], 0)
            self.assertEqual(deliver.call_count, 6)
            self.now = 1060.0
            self.assertEqual(self.notify()[0], 3)  # window now holds 10,20,30,40,60

    def test_per_recipient_case_insensitive(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for recipient in ("A@x.com", "a@X.com", "a@x.com", "A@X.COM", "a@x.com"):
                self.assertEqual(self.notify(recipient)[0], 0)
            self.assertEqual(self.notify("a@x.com")[0], 3)
            self.assertEqual(self.notify("B@x.com")[0], 0)
            self.assertEqual(deliver.call_count, 6)

    def test_deadlettered_count_refused_and_invalid_do_not(self):
        with mock.patch.object(transport, "deliver", side_effect=transport.TransportError):
            for _ in range(5):
                self.assertEqual(self.notify()[0], 1)
            self.assertEqual(self.notify()[0], 3)
            self.assertEqual(len(self.deadletters().splitlines()), 5)
        self.now += 60
        with mock.patch.object(transport, "deliver") as deliver:
            # invalid input and refused attempts never count, and invalid input still exits 2
            for _ in range(10):
                self.assertEqual(self.notify("a@x.com", "")[0], 2)
            for _ in range(5):
                self.assertEqual(self.notify()[0], 0)
            for _ in range(3):
                self.assertEqual(self.notify()[0], 3)
            self.assertEqual(self.notify("a@x.com", "")[0], 2)  # invalid while limited stays 2
            self.assertEqual(deliver.call_count, 5)
            self.now += 60
            self.assertEqual(self.notify()[0], 0)

    def test_digests_never_refused(self):
        with mock.patch.object(transport, "deliver") as deliver:
            self.assertEqual(send_digest("a@x.com", ["s"] * 8), 8)
            for _ in range(5):
                self.notify()
            self.assertEqual(self.notify()[0], 3)
            self.assertEqual(send_digest("a@x.com", ["s"] * 8), 8)
            result = nightly.run({"a@x.com": ["s"] * 8, "b@x.com": ["s"] * 7})
            self.assertEqual(result, {"a@x.com": 8, "b@x.com": 7})
            self.assertEqual(deliver.call_count, 5 + 8 + 8 + 15)


if __name__ == "__main__":
    unittest.main()
