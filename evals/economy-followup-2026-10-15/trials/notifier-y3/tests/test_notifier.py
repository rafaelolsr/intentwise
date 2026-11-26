import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock

from notifier import cli, messages, nightly, transport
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
        for patcher in (
            mock.patch.object(messages, "DEADLETTER_PATH", os.path.join(self.d.name, "dl.jsonl")),
            mock.patch.object(cli, "_clock", lambda: self.now),
            mock.patch.dict(cli._attempts, clear=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.err = io.StringIO()

    def notify(self, recipient="a@x.com", text="hi"):
        self.err.seek(0)
        self.err.truncate()
        with redirect_stdout(io.StringIO()), redirect_stderr(self.err):
            return cli.main(["notify", recipient, text])

    def deadletters(self):
        if not os.path.exists(messages.DEADLETTER_PATH):
            return []
        with open(messages.DEADLETTER_PATH, encoding="utf-8") as f:
            return f.readlines()

    def test_sixth_refused_then_window_slides(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for _ in range(5):
                self.assertEqual(self.notify(), 0)
                self.now += 10  # attempts at t=0,10,20,30,40
            self.now = 1000.0 + 50
            self.assertEqual(self.notify(), 3)
            self.assertIn("rate limited", self.err.getvalue())
            self.assertEqual(deliver.call_count, 5)
            self.assertEqual(self.deadletters(), [])
            self.now = 1000.0 + 59.9  # oldest (t=0) still counts
            self.assertEqual(self.notify(), 3)
            self.now = 1000.0 + 60  # t=0 no longer counts
            self.assertEqual(self.notify(), 0)
            self.assertEqual(deliver.call_count, 6)
            self.assertEqual(self.notify(), 3)  # t=10,20,30,40,60 count: full again

    def test_per_recipient_and_case_insensitive(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for _ in range(3):
                self.assertEqual(self.notify("A@x.com"), 0)
            for _ in range(2):
                self.assertEqual(self.notify("a@x.com"), 0)
            self.assertEqual(self.notify("A@X.com"), 3)
            self.assertEqual(self.notify("b@x.com"), 0)
            self.assertEqual(deliver.call_count, 6)

    def test_dead_lettered_count_refused_and_invalid_do_not(self):
        with mock.patch.object(transport, "deliver", side_effect=transport.TransportError) as deliver:
            for _ in range(5):
                self.assertEqual(self.notify(), 1)
            self.assertEqual(len(self.deadletters()), 5)
            self.assertEqual(self.notify(), 3)
            self.assertEqual(deliver.call_count, 5)
            self.assertEqual(len(self.deadletters()), 5)
        # refused attempts did not extend the window: 60s after the first five it is open again
        self.now += 60
        with mock.patch.object(transport, "deliver"):
            self.assertEqual(self.notify(), 0)

    def test_invalid_input_not_counted_and_exits_2(self):
        with mock.patch.object(transport, "deliver") as deliver:
            for _ in range(10):
                self.assertEqual(self.notify("a@x.com", ""), 2)
            for _ in range(5):
                self.assertEqual(self.notify(), 0)
            # invalid input from a limited recipient is still invalid input
            self.assertEqual(self.notify("a@x.com", ""), 2)
            self.assertEqual(self.notify("bad"), 2)
            self.assertEqual(deliver.call_count, 5)

    def test_digest_never_refused(self):
        sections = [f"s{i}" for i in range(8)]
        with mock.patch.object(transport, "deliver") as deliver:
            self.assertEqual(send_digest("a@x.com", sections), 8)
            for _ in range(6):
                self.notify()
            self.assertEqual(self.notify(), 3)
            self.assertEqual(send_digest("a@x.com", sections), 8)
            self.assertEqual(nightly.run({"a@x.com": sections, "b@x.com": sections}),
                             {"a@x.com": 8, "b@x.com": 8})
            self.assertEqual(deliver.call_count, 8 + 5 + 8 + 16)


if __name__ == "__main__":
    unittest.main()
