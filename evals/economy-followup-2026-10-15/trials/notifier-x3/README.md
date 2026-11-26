# notifier

Sends short text messages to recipients.

- `notifier notify RECIPIENT TEXT` — interactive send. Exit 0 sent, 1 delivery failed (message dead-lettered), 2 invalid input, 3 rate limited (more than 5 messages to the same recipient, compared case-insensitively, in a rolling 60 seconds; state is in process memory only). Digests are never rate limited.
- `notifier.digest.send_digest(recipient, sections)` — sends one message per section; used by `python -m notifier.nightly`.

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`
