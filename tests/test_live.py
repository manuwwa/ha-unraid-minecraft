"""Read-only integration tests against a live Unraid server."""
import asyncio
import os
from pathlib import Path
import runpy

import aiohttp
import pytest

SOURCE = Path(__file__).parents[1] / "custom_components" / "minecraft_manager"
Q = runpy.run_path(str(SOURCE / "queries.py"))
LABEL = runpy.run_path(str(SOURCE / "const.py"))["LABEL"]

ADDRESS = runpy.run_path(str(SOURCE / "address.py"))
HOST = os.getenv("UNRAID_URL", "")
SERVER = ADDRESS["server_url"](HOST, legacy=True) if HOST else None
KEY = os.getenv("UNRAID_API_KEY", "")
WANTED = os.getenv("UNRAID_CONTAINER_ID", "")

pytestmark = pytest.mark.skipif(not (HOST and KEY), reason="UNRAID_URL / UNRAID_API_KEY not set")


def assert_read_only(document):
    assert document.lstrip().startswith(("{", "query", "subscription")), "read-only tests"
    assert "mutation" not in document, "read-only tests"


async def _query(document, variables):
    assert_read_only(document)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
        async with session.post(
            SERVER / "graphql", allow_redirects=False, json={"query": document, "variables": variables},
            headers={"x-api-key": KEY},
        ) as response:
            body = await response.json(content_type=None)
    assert not body.get("errors"), body["errors"]
    return body["data"]


def query(document, variables=None):
    return asyncio.run(_query(document, variables or {}))


async def _cpu(container_id):
    assert_read_only(Q["STATS"])
    async with asyncio.timeout(20):
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(
                ADDRESS["stats_url"](SERVER), protocols=("graphql-transport-ws",)
            ) as ws:
                if SERVER.scheme == "https" and not ws.get_extra_info("ssl_object"):
                    raise RuntimeError("Insecure WebSocket redirect")
                await ws.send_json({"type": "connection_init", "payload": {"x-api-key": KEY}})
                async for msg in ws:
                    message = msg.json()
                    if message["type"] == "connection_ack":
                        await ws.send_json({"id": "1", "type": "subscribe",
                                            "payload": {"query": Q["STATS"]}})
                    elif message["type"] == "next":
                        stats = message["payload"]["data"]["dockerContainerStats"]
                        if stats["id"].split(":")[-1] == container_id.split(":")[-1]:
                            return stats["cpuPercent"]
                    else:
                        assert message["type"] != "error", message["payload"]


@pytest.fixture(scope="module")
def containers():
    return query(Q["DISCOVER"])["docker"]["containers"]


@pytest.fixture(scope="module")
def labelled(containers):
    return [c for c in containers if (c.get("labels") or {}).get(LABEL)]


@pytest.fixture(scope="module")
def server(labelled):
    """Status of the chosen server, fetched the same way the integration does it."""
    matches = [c for c in labelled if c["id"].split(":")[-1].startswith(WANTED.split(":")[-1])]
    assert matches, "No labelled container matches UNRAID_CONTAINER_ID"
    data = query(
        f"query ($id: PrefixedID!) {{ docker {{ s0: container(id: $id) {{ {Q['STATUS_FIELDS']} }} }} }}",
        {"id": matches[0]["id"]})
    return data["docker"]["s0"]


def test_container_list(containers, labelled, capsys):
    assert containers
    with capsys.disabled():
        print()
        for container in labelled:
            docker_id = container["id"].split(":")[-1]
            label = (container.get("labels") or {}).get(LABEL, "-")
            print(f"{docker_id}  {container['names'][0].lstrip('/')}  [{label}]")


def test_label_present(labelled):
    assert labelled, f"No container has the {LABEL} label"


def test_server_status(server):
    assert server, "container(id) returned nothing"
    assert server["state"] in {"RUNNING", "EXITED", "PAUSED"}


def test_cpu_stats(server):
    assert server, "container(id) returned nothing"
    if server["state"] != "RUNNING":
        pytest.skip("server is not running")
    assert asyncio.run(_cpu(server["id"])) is not None


def test_update_status(server, capsys):
    """Read the cached flag only; refreshing digests would be a mutation."""
    assert server, "container(id) returned nothing"
    data = query(
        "query ($id: PrefixedID!) { docker { container(id: $id) { isUpdateAvailable } } }",
        {"id": server["id"]})
    available = data["docker"]["container"]["isUpdateAvailable"]
    with capsys.disabled():
        print(f"\nisUpdateAvailable: {available}")
    if available is None:
        pytest.skip("Unraid has no update information for this container yet")
    assert isinstance(available, bool)
