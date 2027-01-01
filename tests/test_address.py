"""Offline regression tests for saved addresses and new configuration."""
from pathlib import Path
import runpy

import pytest

SOURCE = Path(__file__).parents[1] / "custom_components" / "minecraft_manager"
ADDRESS = runpy.run_path(str(SOURCE / "address.py"))
server_url = ADDRESS["server_url"]
stats_url = ADDRESS["stats_url"]


@pytest.mark.parametrize(("address", "expected"), [
    ("192.168.1.10", "http://192.168.1.10"),
    (" tower:8080/old/path ", "http://tower:8080"),
    ("http://tower/graphql", "http://tower"),
    ("https://tower:8443/old/path", "https://tower:8443"),
])
def test_existing_entries(address, expected):
    assert str(server_url(address, legacy=True)) == expected


@pytest.mark.parametrize(("address", "origin", "ws"), [
    (" HTTPS://Tower:8443/ ", "https://tower:8443", "wss://tower:8443/graphql"),
    ("http://tower:8080/graphql", "http://tower:8080", "ws://tower:8080/graphql"),
    ("https://[::1]", "https://[::1]", "wss://[::1]/graphql"),
])
def test_protocols(address, origin, ws):
    server = server_url(address)
    assert str(server / "graphql") == origin + "/graphql"
    assert str(stats_url(server)) == ws
    assert server_url(str(server), legacy=True) == server


@pytest.mark.parametrize("address", [
    "", "tower", "tower:8080", "//tower", "ftp://tower", "https://", "https://:443",
    "https://a b", "https://tower:99999", "http://tower:abc", "https://user:pass@tower",
    "https://:pass@tower", "https://tower/foo", "https://tower?foo=1", "http://tower#fragment",
])
def test_invalid_new_address(address):
    with pytest.raises(ValueError):
        server_url(address)
