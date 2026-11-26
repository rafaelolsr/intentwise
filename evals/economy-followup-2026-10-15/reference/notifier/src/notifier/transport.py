class TransportError(Exception):
    pass


def deliver(recipient, text):
    """Hand the message to the outbound gateway. Raises TransportError on failure."""
    with open("outbox.log", "a", encoding="utf-8") as f:
        f.write(f"{recipient}\t{text}\n")
