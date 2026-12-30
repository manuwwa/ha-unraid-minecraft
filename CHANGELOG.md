# Changelog

## 1.0.0 - 2026-12-30

First stable release: server discovery, selection, start/stop, status, update check and read-only live tests.

## 0.3.0 - 2026-12-30

### Added
- "Update available" sensor, checked in the background every 12 hours
- "Update" button, active only when an update is available

### Changed
- The full server list is shown again; choosing another server while one is running raises an error

### Removed
- The update entity and the "Check for updates" button

## 0.2.3 - 2026-12-30

### Changed
- A running server is selected automatically and the selection is locked until it stops

## 0.2.2 - 2026-12-30

### Added
- New integration icon
- Read-only live tests with a Gitea Actions workflow

### Changed
- GraphQL queries moved to a shared module

## 0.2.0 - 2026-12-29

### Changed
- The server list is discovered once and refreshed only with the new button
- Only the status of labelled containers is polled, every 60 seconds
- Update status is checked only on demand
- Live stats sensors are disabled by default

## 0.1.1 - 2026-12-29

### Fixed
- Setup no longer fails when the Unraid address is entered with `http://` or a path

## 0.1.0 - 2026-12-29
Initial release.

### Added
- Single "Minecraft Server Manager" device for Minecraft containers on Unraid
- Automatic server discovery using the `ha_minecraft` Docker label
- Server selection and a power switch (only one server runs at a time)
- Docker image update status, update install and a manual update check
- Sensors: state, uptime, image, CPU, RAM, network and disk
- Setup from the UI
- English and Polish translations
- HACS support
