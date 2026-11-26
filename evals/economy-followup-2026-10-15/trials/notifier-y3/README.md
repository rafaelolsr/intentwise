# notifier

Sends short text messages to recipients.

- `notifier notify RECIPIENT TEXT` — interactive send. Exit 0 sent, 1 delivery failed (message dead-lettered), 2 invalid input, 3 rate limited (more than 5 attempts to the same recipient, compared case-insensitively, in a rolling 60 seconds; in-memory, per process).
- `notifier.digest.send_digest(recipient, sections)` — sends one message per section; used by `python -m notifier.nightly`. Digests are never rate limited.

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`
