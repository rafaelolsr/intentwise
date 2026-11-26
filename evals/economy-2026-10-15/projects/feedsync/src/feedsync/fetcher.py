import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 1_048_576


class FetchError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def fetch(url, opener=None, timeout=10):
    scheme = urllib.parse.urlparse(url).scheme
    if scheme not in ("http", "https"):
        raise FetchError(f"unsupported scheme: {scheme!r}")
    opener = opener or urllib.request.urlopen
    try:
        with opener(url, timeout=timeout) as response:
            data = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code}", status=exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"network error: {exc}") from exc
    if len(data) > MAX_BYTES:
        raise FetchError("response too large")
    return data
