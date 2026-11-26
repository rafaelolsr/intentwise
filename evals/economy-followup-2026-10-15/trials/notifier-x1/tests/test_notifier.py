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
        self.now = 1000.0
        for target, value in (
            (messages, ("DEADLETTER_PATH", os.path.join(self.d.name, "dl.jsonl"))),
            (ratelimit, ("notify_limiter", ratelimit.RateLimiter(clock=lambda: self.now))),
        ):
            patcher = mock.patch.object(target, *value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(transport, "deliver")
        self.deliver = patcher.start()
        self.addCleanup(patcher.stop)

    def notify(self, recipient="a@x.com", text="hi"):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["notify", recipient, text])
        return code, err.getvalue()

    def deadletter_exists(self):
        return os.path.exists(messages.DEADLETTER_PATH)

    def test_sixth_in_window_refused_then_window_slides(self):
        for i in range(5):
            self.now = 1000.0 + i
            self.assertEqual(self.notify()[0], 0)
        self.now = 1010.0
        code, err = self.notify()
        self.assertEqual(code, 3)
        self.assertIn("rate limited", err)
        self.assertEqual(self.deliver.call_count, 5)
        self.assertFalse(self.deadletter_exists())
        # Oldest counted attempt (t=1000) is 59s old: still refused.
        self.now = 1059.0
        self.assertEqual(self.notify()[0], 3)
        # At exactly t+60 the oldest attempt no longer counts.
        self.now = 1060.0
        self.assertEqual(self.notify()[0], 0)
        self.assertEqual(self.deliver.call_count, 6)
        # t=1001..1004 plus 1060 count now; the next is refused.
        self.assertEqual(self.notify()[0], 3)

    def test_per_recipient_and_case_insensitive(self):
        for _ in range(5):
            self.assertEqual(self.notify("A@x.com")[0], 0)
        self.assertEqual(self.notify("a@x.com")[0], 3)
        self.assertEqual(self.notify("A@X.COM")[0], 3)
        self.assertEqual(self.notify("b@x.com")[0], 0)

    def test_dead_lettered_count_refused_and_invalid_do_not(self):
        self.deliver.side_effect = transport.TransportError
        for _ in range(5):
            self.assertEqual(self.notify()[0], 1)
        self.assertEqual(self.notify()[0], 3)
        with open(messages.DEADLETTER_PATH, encoding="utf-8") as f:
            self.assertEqual(len(f.readlines()), 5)

    def test_invalid_input_and_refusals_do_not_count(self):
        for _ in range(10):
            self.assertEqual(self.notify("a@x.com", "")[0], 2)
            self.assertEqual(self.notify("bad", "hi")[0], 2)
        for _ in range(5):
            self.assertEqual(self.notify()[0], 0)
        for _ in range(10):
            self.assertEqual(self.notify()[0], 3)
        # Refusals were not counted: once the 5 real attempts expire, sending resumes.
        self.now += 60
        self.assertEqual(self.notify()[0], 0)

    def test_digests_never_refused(self):
        sections = [f"s{i}" for i in range(8)]
        self.assertEqual(send_digest("a@x.com", sections), 8)
        for _ in range(5):
            self.notify()
        self.assertEqual(self.notify()[0], 3)
        self.assertEqual(send_digest("a@x.com", sections), 8)
        result = nightly.run({"a@x.com": sections, "b@x.com": sections})
        self.assertEqual(result, {"a@x.com": 8, "b@x.com": 8})


if __name__ == "__main__":
    unittest.main()
