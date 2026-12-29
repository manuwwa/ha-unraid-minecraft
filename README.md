# ha-unraid-minecraft

**Minecraft Server Manager** for Home Assistant and Unraid.

A custom integration that manages Minecraft servers running as Docker containers on Unraid.
It creates one device where you pick a server from a list and control it. Only one server runs at a time.

## Requirements
- Home Assistant with network access to Unraid
- Unraid with the GraphQL API enabled (`http://<ip>/graphql`)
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
2. Enter the Unraid IP address and API key.

After adding, removing or editing a container, press **Refresh server list**. Status is polled every 60 s.

## Entities
| Entity | Description |
|---|---|
| Server (select) | Picks a server; selecting does not start anything |
| Power (switch) | Starts the selected server (stops other labelled ones first) or stops it |
| Update (update) | Shows whether a new Docker image is available and installs it |
| Refresh server list (button) | Looks for labelled containers |
| Check for updates (button) | Refreshes image information |
| State, Uptime, Image (sensor) | Container details |
| CPU, RAM, RAM usage, Network, Disk (sensor) | Live stats of a running server (WebSocket), disabled by default |

All entities refer to the currently selected server.

## Languages
English and Polish (`translations/`).

## Notes
- Updates cover the Docker image, not the modpack version.
- The connection uses HTTP, so the API key is sent unencrypted. Use it on a trusted network only.
- For player count, use the built-in Minecraft Server integration.

## Troubleshooting
Enable debug logs in `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.minecraft_manager: debug
```

## Status
Version 0.1.0, untested on a live instance (syntax checked only).

## Releasing
Bump `version` in `manifest.json`, commit, then `git tag v0.1.0 && git push origin main v0.1.0`.
The repository is mirrored to GitHub, where a workflow publishes the release.
