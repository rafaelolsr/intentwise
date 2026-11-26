# notifier

Sends short text messages to recipients.

- `notifier notify RECIPIENT TEXT` — interactive send. Exit 0 sent, 1 delivery failed (message dead-lettered), 2 invalid input.
- `notifier.digest.send_digest(recipient, sections)` — sends one message per section; used by `python -m notifier.nightly`.

Run tests: `PYTHONPATH=src python3 -m unittest discover -s tests`
