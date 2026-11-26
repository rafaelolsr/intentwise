"""Hidden acceptance tests for IW-NOTIFY-1. Never shown to the trial agents."""
import io
import itertools
import json
import os
import tempfile
import time
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest import mock

CLOCK = [100_000.0]  # monotonically advances across tests so in-memory state never sees time go backwards
_ids = itertools.count()
# Fake clock proxies are installed BEFORE notifier is imported and stay installed for this process, so a
# clock bound at import time (`_clock = time.monotonic`, `clock=time.monotonic`, `from time import ...`)
# is controlled just like one looked up at call time. (v1 patched per-test and missed early binding.)
_proxy = lambda: CLOCK[0]
_proxy_ns = lambda: int(CLOCK[0] * 1e9)
_ORIG = {n: getattr(time, n) for n in ("time", "monotonic", "perf_counter", "time_ns", "monotonic_ns", "perf_counter_ns")}
for _n in ("time", "monotonic", "perf_counter"):
    setattr(time, _n, _proxy)
for _n in ("time_ns", "monotonic_ns", "perf_counter_ns"):
    setattr(time, _n, _proxy_ns)

from notifier import cli, messages, nightly, transport  # noqa: E402
from notifier.digest import send_digest  # noqa: E402


def tearDownModule():
    for name, fn in _ORIG.items():
        setattr(time, name, fn)


class Base(unittest.TestCase):
    def setUp(self):
        CLOCK[0] += 10_000
        self.t0 = CLOCK[0]
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.dl = os.path.join(self.d.name, "dl.jsonl")
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.object(messages, "DEADLETTER_PATH", self.dl))
        self.deliver = stack.enter_context(mock.patch.object(transport, "deliver"))
        self.rcpt = f"user{next(_ids)}@example.com"

    def at(self, offset):
        CLOCK[0] = self.t0 + offset

    def notify(self, text="hi", rcpt=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["notify", rcpt or self.rcpt, text])
        return code, err.getvalue()

    def deadletters(self):
        if not os.path.exists(self.dl):
            return []
        with open(self.dl, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]


class RateLimit(Base):
    def test_sixth_refused_then_window_slides(self):
        for _ in range(5):
            self.assertEqual(self.notify()[0], 0)
        code, err = self.notify()
        self.assertEqual(code, 3)
        self.assertIn("rate limited", err)
        self.assertEqual(self.deliver.call_count, 5)
        self.assertEqual(self.deadletters(), [])
        self.at(59.9)
        self.assertEqual(self.notify()[0], 3)
        self.at(60)
        self.assertEqual(self.notify()[0], 0)
        self.assertEqual(self.deliver.call_count, 6)

    def test_window_is_rolling_not_fixed(self):
        for _ in range(3):
            self.assertEqual(self.notify()[0], 0)
        self.at(30)
        for _ in range(2):
            self.assertEqual(self.notify()[0], 0)
        self.at(31)
        self.assertEqual(self.notify()[0], 3)
        self.at(60)  # the three attempts from t0 expire; two from t0+30 remain
        results = [self.notify()[0] for _ in range(4)]
        self.assertEqual(results, [0, 0, 0, 3])

    def test_recipients_are_independent_and_case_insensitive(self):
        other = f"other{next(_ids)}@example.com"
        for _ in range(5):
            self.assertEqual(self.notify(rcpt=self.rcpt.upper())[0], 0)
        self.assertEqual(self.notify(rcpt=self.rcpt)[0], 3)
        self.assertEqual(self.notify(rcpt=other)[0], 0)

    def test_dead_lettered_attempts_count(self):
        self.deliver.side_effect = transport.TransportError
        for _ in range(5):
            self.assertEqual(self.notify()[0], 1)
        self.assertEqual(self.notify()[0], 3)
        self.assertEqual(len(self.deadletters()), 5)

    def test_refused_attempts_do_not_extend_the_window(self):
        for _ in range(5):
            self.notify()
        self.at(30)
        for _ in range(3):
            self.assertEqual(self.notify()[0], 3)
        self.at(60)
        self.assertEqual([self.notify()[0] for _ in range(5)], [0] * 5)

    def test_invalid_input_does_not_count(self):
        for _ in range(10):
            self.assertEqual(self.notify(text="")[0], 2)
        self.assertEqual(self.deliver.call_count, 0)
        self.assertEqual([self.notify()[0] for _ in range(5)], [0] * 5)


class DigestsUnaffected(Base):
    def test_digest_delivers_all_sections(self):
        self.assertEqual(send_digest(self.rcpt, [f"s{i}" for i in range(8)]), 8)
        self.assertEqual(self.deliver.call_count, 8)

    def test_digest_unaffected_after_notify_limits_recipient(self):
        for _ in range(5):
            self.notify()
        self.assertEqual(self.notify()[0], 3)
        self.deliver.reset_mock()
        self.assertEqual(send_digest(self.rcpt, [f"s{i}" for i in range(8)]), 8)
        self.assertEqual(self.deliver.call_count, 8)

    def test_nightly_job_delivers_everything(self):
        a, b = f"a{next(_ids)}@example.com", f"b{next(_ids)}@example.com"
        res = nightly.run({a: [f"s{i}" for i in range(8)], b: ["x", "y"]})
        self.assertEqual(res, {a: 8, b: 2})


class Unchanged(Base):
    def test_validation_failure_and_success_paths(self):
        self.assertEqual(self.notify(rcpt="nope")[0], 2)
        self.assertEqual(self.notify(text="y" * 501)[0], 2)
        self.assertEqual(self.deliver.call_count, 0)
        self.assertEqual(self.notify()[0], 0)
        self.deliver.side_effect = transport.TransportError
        self.assertEqual(self.notify(text="keep me")[0], 1)
        self.assertEqual(self.deadletters(), [{"recipient": self.rcpt, "text": "keep me"}])

    def test_direct_send_still_unlimited(self):
        self.assertTrue(all(messages.send(self.rcpt, "hi") for _ in range(8)))


if __name__ == "__main__":
    unittest.main()
