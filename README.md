# Lumalou for Home Assistant

Control a Fisher-Price Lumalou (`gld09`) locally over Bluetooth Low Energy. The integration uses the [Lumalou Python library](https://github.com/stramanu/lumalou); it does not use a cloud service.

The integration adds:

- **Light**: Cloud backlight entity with on/off and brightness control, plus a
  separate **Light color** selector and **Light duration** selector.
- **Media player**: Audio playback, source selection, and volume, plus a
  **Playlist duration** selector.
- **Clock**: **Clock display** switch, **Clock brightness** slider (`0–9`),
  **Clock format** selector (12-hour AM/PM or 24-hour), and a **Sync clock**
  button. The clock also syncs automatically on every BLE connection and every
  24 hours while connected.
- **Sleep & Nap**: **Nap timer** selector, **Nap alarm** selector, **Nap timer**
  binary sensor, **Ready to rise** switch, **Ready to rise alarm status**
  sensor, and **Alarm ringing** binary sensor.
- **Routines**: **Routine mode** switch, **Routine music**, **Task reward
  sounds**, and **Routine reward sounds** switches, **Routine volume** slider
  (`0–9`), and buttons to **Start routine**, **Complete routine step**,
  **Previous routine step**, **Restart routine**, **Complete routine**, and
  **Cancel routine**.
- **Status sensors**: **Operation mode** and **Current stage** sensors.
- **Services**: `lumalou.set_music_playlist`, `lumalou.set_day_routine`,
  `lumalou.set_ready_to_rise_times`, `lumalou.set_sleepy_times`, and
  `lumalou.set_ready_to_rise_alarms` for configuring playlists, daily routines,
  and weekly schedules.

The `0.2.1-beta.2` test build includes temporary configuration buttons for
testing the device-wide master power, global light state, direct cloud-backlight
off, and LED brightness commands independently. These commands may affect the
backlight or audio; they are diagnostic controls, not independent star-light
controls. The existing **Light color** selector tests the separate color
command.

This project is independent and is not affiliated with or endorsed by Mattel or Fisher-Price.

<!-- ha-marketplace:exclude-start -->
## Install from the Home Assistant [Marketplace](https://contributors.home-assistant.io/marketplace/)

[![Open Lumalou in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=niro1987&repository=homeassistant-lumalou&category=integration)

For Home Assistant 2026.11 and newer:

1. Open the Marketplace link above and connect your GitHub account if prompted.
2. Add this repository as a custom repository, then install **Lumalou**.
3. Go to **Settings → Devices & services → Add integration** and search for **Lumalou**. Confirm the discovered device, or enter its Bluetooth address if it is not discovered.

This repository is not yet in the shared Marketplace catalog, so use the link above to add it as a custom repository. On a first install, Home Assistant loads the config flow without a restart. See the [Marketplace guide for custom repositories](https://contributors.home-assistant.io/marketplace/guides/catalog/#the-link-to-your-repository) for details.

### Older Home Assistant versions

Before Home Assistant 2026.11, install through HACS:

1. In HACS, open **Integrations → Custom repositories**.
2. Add `https://github.com/niro1987/homeassistant-lumalou` with category **Integration**.
3. Install **Lumalou**, restart Home Assistant, then add it under **Settings → Devices & services**.
<!-- ha-marketplace:exclude-end -->

## Requirements

- Home Assistant with a connectable Bluetooth adapter in range, or a supported Bluetooth proxy that allows connections.
- A Fisher-Price Lumalou (`gld09`).

Home Assistant's Bluetooth integration manages adapters and discovery. Keep the device powered on and within range while setting it up.

## Development

The integration is in `custom_components/lumalou`. The `lumalou` package implements the local BLE protocol and is installed by Home Assistant from PyPI. Marketplace uses the repository's `hacs.json` metadata; the HACS validation action and Hassfest run on pushes and pull requests. To list the repository in the shared Marketplace catalog, it must meet the [catalog requirements](https://contributors.home-assistant.io/marketplace/guides/catalog/#before-you-open-the-pull-request), including valid GitHub topics, passing validation, a published release, and an accepted listing PR in [hacs/default](https://github.com/hacs/default).

## License and attribution

This repository is MIT-licensed. The protocol implementation is the separate MIT-licensed [stramanu/lumalou](https://github.com/stramanu/lumalou) project. "Fisher-Price" and "Lumalou" are trademarks of their respective owners.
