# ha-unraid-minecraft

**Minecraft Server Manager** for Home Assistant and Unraid.

A custom integration that manages Minecraft servers running as Docker containers on Unraid.
It creates one device where you pick a server from a list and control it. Only one server runs at a time.

## Requirements
- Home Assistant with network access to Unraid
- Unraid with the GraphQL API enabled at `/graphql`
- An API key allowed to read, start, stop and update Docker containers

## Unraid setup
1. Create an API key (Settings -> Management Access -> API Keys).
2. For every Minecraft container: Edit -> Add another Path, Port, Variable... -> Config Type: **Label**
   - Key: `ha_minecraft`
   - Value: the name shown in the list, e.g. `Minecolonies Create` (unique per server)

## Installation

### HACS (recommended)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=manuwwa&repository=ha-unraid-minecraft&category=integration)

Click the button above, or add it by hand:

1. Open HACS -> three-dot menu -> **Custom repositories**.
2. Repository: `https://github.com/manuwwa/ha-unraid-minecraft`, type: **Integration**.
3. Find **Minecraft Server Manager**, click **Download**.
4. Restart Home Assistant.

### Manual
Copy `custom_components/minecraft_manager` to `/config/custom_components/` and restart Home Assistant.

## Configuration
1. Settings -> Devices & services -> **Add integration** -> Minecraft Server Manager.
2. Enter the full Unraid URL and API key. Use `https://unraid.example.com` or include a custom port, e.g. `https://unraid.example.com:8443`. The integration adds `/graphql` and checks access before saving.

HTTPS uses WSS for live stats. By default, Home Assistant verifies the certificate and hostname. Use the final server URL directly as API requests do not follow redirects. There is no automatic fallback to HTTP.

For a self-signed certificate, you can enable **Trust untrusted certificates (at your own risk)** during setup or reconfiguration. This disables certificate and hostname checks for HTTPS and WSS for this entry. Traffic remains encrypted, but an attacker could impersonate Unraid and obtain your API key. The option is off by default and resets when you save an HTTP URL.

If your server only supports HTTP, explicitly enter e.g. `http://192.168.1.10`. HTTP and WS send the API key without encryption. Use them only on a trusted network.

### Upgrading from 1.0.0 or earlier
Existing IP addresses and hostnames without a scheme keep using HTTP. Earlier versions ignored even an explicit `https://` prefix. Such entries now use HTTPS with certificate verification enabled by default.

To change the protocol, hostname or port, open **Settings → Devices & services → Minecraft Server Manager → ⋮ → Reconfigure** on the existing entry. Leave the key blank to reuse it. This keeps the device, entities and saved server selection. If validation fails, the previous settings remain in place.

After adding, removing or editing a container, press **Refresh server list**. Status is polled every 60 s.

## Entities
| Entity | Description |
|---|---|
| Server (select) | Picks a server; selecting does not start anything. The running server is selected automatically and cannot be changed until it stops |
| Power (switch) | Starts the selected server (stops other labelled ones first) or stops it |
| Update available (binary sensor) | New Docker image for the selected server, checked every 12 h |
| Update (button) | Installs it |
| Refresh server list (button) | Looks for labelled containers |
| State, Uptime, Image (sensor) | Container details |
| CPU, RAM, RAM usage, Network, Disk (sensor) | Live stats of a running server (WebSocket), disabled by default |

All entities refer to the currently selected server.

## Languages
English and Polish (`translations/`).

## Notes
- Updates cover the Docker image, not the modpack version.
- For player count, use the built-in Minecraft Server integration.

## Troubleshooting
Enable debug logs in `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.minecraft_manager: debug
```

## Status
Stable since 1.0.0.

## Releasing
Update `version` in `manifest.json` and add a matching section to `CHANGELOG.md`. Commit the changes, tag that commit with the version prefixed by `v` (e.g. `v1.2.0`), and push both `main` and the tag. Publish a GitHub release for that tag using the matching changelog section.

## Testing
Address tests run offline. Configuration flow tests also run if `homeassistant` is installed (use `python -m pytest`). The live tests in `tests/test_live.py` run against a real Unraid server and are **read-only**: they send only queries and one stats subscription, and the test client refuses mutations.

1. Create a **separate API key with Docker read permission only** (Settings -> Management Access -> API Keys). This is what really protects the server.
2. Make sure at least one container has the `ha_minecraft` label and is running (tests never start it).
3. Set up and run:

```bash
python -m venv .venv
source .venv/bin/activate          # fish: source .venv/bin/activate.fish
pip install -r requirements-test.txt
cp .env.example .env               # fill it in, never commit it
set -a; source .env; set +a        # fish: export (grep -v '^#' .env)
pytest -v
```

| Variable | Meaning |
|---|---|
| `UNRAID_URL` | Unraid URL, e.g. `https://unraid.example.com` (bare hosts still use HTTP) |
| `UNRAID_API_KEY` | the read-only key |
| `UNRAID_CONTAINER_ID` | Docker ID of a server; optional (the first labelled one is used if empty) |

You can get the ID from the container list test, which prints ID, name and label:

    pytest -v -k container_list

Alternatively, run on Unraid: `docker ps -a --no-trunc -q -f name=NAME`

### Gitea Actions
`.gitea/workflows/tests.yml` runs the tests on every push to `main`. It needs a Gitea runner with network access to Unraid and the three variables above stored as repository secrets.
Do not run the runner on the production server: a runner with access to the Docker socket can control the whole host.

## Disclaimer
This is an unofficial project. It is not approved by or associated with Mojang, Microsoft or Lime Technology (Unraid). All trademarks belong to their owners.