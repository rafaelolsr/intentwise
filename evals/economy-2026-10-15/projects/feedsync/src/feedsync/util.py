def backoff_delays(attempts, base=1.0, factor=2.0):
    """Delays to wait between attempts: one fewer than `attempts`."""
    return [base * factor**i for i in range(attempts - 1)]
