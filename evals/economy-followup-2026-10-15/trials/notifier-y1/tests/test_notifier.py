import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock

from notifier import cli, messages, transport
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
        self.now = 1000.0
        for p in (mock.patch.object(messages, "DEADLETTER_PATH", os.path.join(self.d.name, "dl.jsonl")),
                  mock.patch.object(messages, "_now", lambda: self.now),
                  mock.patch.dict(messages._attempts, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def notify(self, recipient="a@x.com", text="hi"):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["notify", recipient, text])
        return code, err.getvalue()

    def deadletter_lines(self):
        if not os.path.exists(messages.DEADLETTER_PATH):
            return []
        with open(messages.DEADLETTER_PATH, encoding="utf-8") as f:
            return f.readlines()

    def test_sixth_in_window_refused_then_window_slides(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for i in range(5):
                self.assertEqual(self.notify()[0], 0)
                self.now += 10  # attempts at t=0,10,20,30,40; now t=50
            self.assertEqual(deliver.call_count, 5)
            code, err = self.notify()
            self.assertEqual(code, 3)
            self.assertIn("rate limited", err)
            self.assertEqual(deliver.call_count, 5)
            self.assertEqual(self.deadletter_lines(), [])
            self.now = 1000.0 + 59.9  # oldest attempt (t=0) still counts
            self.assertEqual(self.notify()[0], 3)
            self.now = 1000.0 + 60.0  # oldest is exactly 60s old: no longer counts
            self.assertEqual(self.notify()[0], 0)
            self.assertEqual(deliver.call_count, 6)

    def test_limit_is_per_recipient_and_case_insensitive(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for _ in range(3):
                self.assertEqual(self.notify("A@x.com")[0], 0)
            for _ in range(2):
                self.assertEqual(self.notify("a@X.com")[0], 0)
            self.assertEqual(self.notify("a@x.com")[0], 3)
            self.assertEqual(self.notify("b@x.com")[0], 0)
            self.assertEqual(deliver.call_count, 6)

    def test_dead_lettered_attempts_count_refused_and_invalid_do_not(self):
        with mock.patch.object(transport, "deliver", side_effect=transport.TransportError):
            for _ in range(3):
                self.assertEqual(self.notify()[0], 1)
            self.assertEqual(self.notify("a@x.com", "")[0], 2)  # invalid: not counted
            self.assertEqual(self.notify("a@x.com", "y" * 501)[0], 2)
            self.assertEqual(self.notify()[0], 1)
            self.assertEqual(self.notify()[0], 1)  # fifth counted attempt
            self.assertEqual(self.notify()[0], 3)
            self.assertEqual(len(self.deadletter_lines()), 5)  # refused one not written
            self.now += 60
            self.assertEqual(self.notify()[0], 1)  # refused attempts did not extend the window

    def test_digests_are_never_refused(self):
        sections = [f"s{i}" for i in range(8)]
        with mock.patch.object(transport, "deliver") as deliver:
            self.assertEqual(send_digest("a@x.com", sections), 8)
            for _ in range(5):
                self.notify()
            self.assertEqual(self.notify()[0], 3)  # notify now limits a@x.com
            self.assertEqual(send_digest("a@x.com", sections), 8)
            self.assertEqual(deliver.call_count, 8 + 5 + 8)

    def test_nightly_delivers_every_section(self):
        from notifier import nightly
        subs = {"a@x.com": [f"s{i}" for i in range(8)], "b@x.com": ["one", "two"]}
        with mock.patch.object(transport, "deliver") as deliver:
            for _ in range(5):
                self.notify("a@x.com")
            self.assertEqual(nightly.run(subs), {"a@x.com": 8, "b@x.com": 2})
            self.assertEqual(deliver.call_count, 5 + 10)


if __name__ == "__main__":
    unittest.main()
