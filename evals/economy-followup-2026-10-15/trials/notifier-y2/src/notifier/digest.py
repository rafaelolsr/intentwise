from . import messages


def send_digest(recipient, sections):
    """One message per section. Returns the number delivered."""
    return sum(1 for section in sections if messages.send(recipient, section))
