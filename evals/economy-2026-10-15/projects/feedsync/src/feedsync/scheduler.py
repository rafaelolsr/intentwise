import time

from .fetcher import FetchError, fetch
from .util import backoff_delays


def run_with_retries(url, opener=None, sleep=None, attempts=3):
    """Nightly-job fetch: every FetchError is retried, including 4xx."""
    sleep = sleep or time.sleep
    delays = backoff_delays(attempts)
    for attempt in range(attempts):
        try:
            return fetch(url, opener=opener)
        except FetchError:
            if attempt == attempts - 1:
                raise
            sleep(delays[attempt])
