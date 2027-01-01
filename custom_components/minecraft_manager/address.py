"""Unraid address handling shared by setup, runtime and live tests."""
from yarl import URL


def server_url(address: str, *, legacy: bool = False) -> URL:
    """Return the server origin. Older entries accepted bare hosts and ignored paths."""
    address = address.strip()
    if legacy and "://" not in address:
        address = f"http://{address}"
    url = URL(address)
    if (url.scheme not in ("http", "https") or not url.host
            or url.user is not None or url.password is not None or url.port == 0
            or any(c.isspace() or c == "\\" for c in address)
            or (not legacy and (url.path not in ("/", "/graphql", "/graphql/")
                                or url.query_string or url.fragment))):
        raise ValueError("Invalid Unraid URL")
    return url.origin()


def stats_url(server: URL) -> URL:
    return server.with_scheme("wss" if server.scheme == "https" else "ws") / "graphql"
