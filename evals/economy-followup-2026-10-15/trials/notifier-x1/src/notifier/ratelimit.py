import time
from collections import defaultdict, deque

WINDOW_SECONDS = 60
MAX_ATTEMPTS = 5


class RateLimited(Exception):
    pass


class RateLimiter:
    """Rolling-window limit per recipient (case-insensitive), kept in process memory."""

    def __init__(self, limit=MAX_ATTEMPTS, window=WINDOW_SECONDS, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self.clock = clock
        self._attempts = defaultdict(deque)

    def acquire(self, recipient):
        """Count an attempt for recipient, or raise RateLimited without counting it."""
        now = self.clock()
        attempts = self._attempts[recipient.lower()]
        # An attempt at time t counts until t + window (exclusive).
        while attempts and now - attempts[0] >= self.window:
            attempts.popleft()
        if len(attempts) >= self.limit:
            raise RateLimited("rate limited")
        attempts.append(now)


# Used only by the interactive notify command; digests never use a limiter.
notify_limiter = RateLimiter()
