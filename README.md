# Lumalou for Home Assistant

Control a Fisher-Price Lumalou (`gld09`) locally over Bluetooth Low Energy. The integration uses the [Lumalou Python library](https://github.com/stramanu/lumalou); it does not use a cloud service.

See the [Lumalou owner's manual](owners-manual.pdf) for product information and device operation.

For direct browser control, see the upstream project's [Lumalou live web app](https://lumalou.emanuelestrazzullo.dev/). It connects to the device locally using Web Bluetooth; use Chrome or Edge on desktop/Android, or Bluefy on iOS.

The integration adds:

- **Light**: Cloud backlight entity with on/off and brightness control, plus a
  separate **Light color** selector.
- **Media player**: Audio playback, source selection, and volume.
- **Diagnostic sensor**: Current operation mode reported by the Lumalou.
- **Light duration**: Configuration selector, disabled by default, for setting
  the backlight timeout.
- **Clock**: **Clock display** switch, **Clock brightness** slider (`0–9`),
  **Clock format** selector (12-hour AM/PM or 24-hour), and **Sync clock**
  button. The clock also syncs automatically on every BLE connection and every
  hour while connected, reapplying the saved clock format each time.
- **Schedule switches**: **Routine mode** enables automatic routine starts, and
  **Ready to Rise** controls the device's Ready-to-Rise status.
- **Routine control**: **Complete routine task** button advances the active
  routine by completing its current task.
- **Ready to Rise button**: **Toggle Ready to Rise** mirrors the remote button
  and toggles the star-light status; the existing switch still sets it directly.
- **Nap service**: `lumalou.nap` starts a nap timer using the website's 15–180
  minute presets.
- **Services**: `lumalou.nap`, `lumalou.set_music_playlist`,
  `lumalou.set_day_routine`, `lumalou.set_ready_to_rise_times`,
  `lumalou.set_sleepy_times`, and
  `lumalou.set_ready_to_rise_alarms` for configuring playlists, daily routines,
  weekly schedules, and nap timers.

This project is independent and is not affiliated with or endorsed by Mattel or Fisher-Price.

## Entities

- `light.*`: Turn the Lumalou cloud backlight on or off and set its brightness
  from `0` to `255`. Brightness is sent to the Lumalou as a value from `0` to
  `9`.
- `select.*`: Choose the backlight color, 12-hour or 24-hour clock format, and
  the backlight duration (`1`, `15`, `30`, `60`, or `90` minutes, or
  continuous). Light duration is disabled by default.
- `media_player.*`: Play or stop audio, select an audio source, and set volume
  from `0` to `100%`.
- `number.*`: Set clock brightness from `0` to `9`.
- `switch.*`: Turn the clock display, Routine mode, and Ready to Rise on or off.
- `button.*`: Synchronize the clock, complete the current routine task, or
  toggle Ready to Rise like the device remote.
- `sensor.*`: Report the Lumalou's current operation mode.

Entity names include the Lumalou device name. Use Home Assistant's **Developer
Tools → States** or **Entities** page to find the exact entity IDs.

The schedule services configure times and routine steps; the switches control
whether the corresponding device modes are enabled. A scheduled routine starts
automatically only while **Routine mode** is on. **Ready to Rise** controls the
separate Ready-to-Rise status; the Ready-to-Rise time and alarm services still
configure their schedules independently.

## Service usage

The Lumalou services accept a `device_id` when more than one Lumalou is
configured. Use the Device ID shown on the Lumalou device page. If only one
Lumalou is configured, `device_id` may be omitted.

The examples below show JSON-compatible `data` payloads. Replace
`"lumalou_device_id"` with an actual Home Assistant device ID, or remove
`device_id` for a single-device setup.

### Start a nap

`lumalou.nap` starts one of the nap timers shown on the Lumalou website. Set
`duration` to one of `15`, `30`, `45`, `60`, `75`, `90`, `105`, `120`, `150`,
or `180` minutes.

```json
{
  "device_id": "lumalou_device_id",
  "duration": 30
}
```

### Set a music playlist

`lumalou.set_music_playlist` accepts up to 12 song names or numeric IDs from
`1` to `18`.

| ID | Song name |
|---:|---|
| 1 | Sleep Baby Sleep |
| 2 | Hour Glass |
| 3 | Frère Jacques |
| 4 | How Lovely the Evening |
| 5 | Tárrega Lágrima |
| 6 | What's the Matter Dear |
| 7 | Suo Gân |
| 8 | Water Color Dreams |
| 9 | Dance of the Jellyfish |
| 10 | Inside the Bubble |
| 11 | Paper Kites |
| 12 | Crickets in Space |
| 13 | Pink Noise |
| 14 | Ocean |
| 15 | Rain |
| 16 | Brown Noise |
| 17 | Nature |
| 18 | Highway |

`NO_SONG` is ID `0`, but it cannot be added to a playlist; it represents no
currently selected song.

```json
{
  "device_id": "lumalou_device_id",
  "songs": [
    "Sleep Baby Sleep",
    "Hour Glass",
    "Pink Noise"
  ]
}
```

Names are matched case-insensitively and may use spaces or underscores. The
following payload uses numeric IDs instead:

```json
{
  "songs": [1, 2, 3]
}
```

The media player's **source** selector chooses an audio mode, not an individual
song. To play tracks configured here, select **Custom Playlist** as the media
player source after setting the playlist. Individual songs such as `Suo Gân`
are not selectable as media-player sources.

### Set a day routine

`lumalou.set_day_routine` accepts a lower-case weekday, an optional start time,
and routine steps. Each step is an array containing task names or task IDs from
`1` to `11`. The complete routine may contain up to 12 tasks.

| Task ID | Routine task |
|---:|---|
| 0 | No task / empty slot |
| 1 | Get dressed |
| 2 | Wash up |
| 3 | Brush teeth |
| 4 | Bathroom |
| 5 | Backpack |
| 6 | Meal |
| 7 | Story |
| 8 | Tidy up |
| 9 | Heart |
| 10 | Swirl |
| 11 | Star |

Task names are case-insensitive and may use spaces, hyphens, or underscores.
For example, `HEART`, `heart`, `HEARTH`, `Get dressed`, and `GET-DRESSED` are
accepted. `HEARTH` is accepted as an alias for `HEART`.

Each outer array entry is one numbered routine step. If a step contains more
than one task ID, those tasks are assigned to the same step. For example,
`[[1, 2], [3], [6]]` creates step 1 with **Get dressed** and **Wash up**, then
step 2 with **Brush teeth**, and step 3 with **Meal**.

Names may be mixed with numeric IDs:

```json
{
  "device_id": "lumalou_device_id",
  "day": "monday",
  "time": "19:30",
  "steps": [
    ["GET_DRESSED"],
    ["BRUSH_TEETH"],
    ["HEARTH"],
    ["STAR"]
  ]
}
```

```json
{
  "device_id": "lumalou_device_id",
  "day": "monday",
  "time": "19:30",
  "steps": [
    [1],
    [3],
    [6]
  ]
}
```

To remove the scheduled start time while keeping the routine steps, omit `time`
or set it to `null`:

```json
{
  "day": "monday",
  "time": null,
  "steps": [[1], [3], [6]]
}
```

### Set Ready to Rise times

`lumalou.set_ready_to_rise_times` sets the weekly Ready to Rise wake time. Omit
a day or set it to `null` to disable that day.

```json
{
  "device_id": "lumalou_device_id",
  "monday": "07:00",
  "tuesday": "07:00",
  "wednesday": "07:00",
  "thursday": "07:00",
  "friday": "07:00",
  "saturday": "08:30",
  "sunday": null
}
```

### Set Sleepy times

`lumalou.set_sleepy_times` sets the weekly Sleepy time. Times use 24-hour
`HH:MM` format; omitted or `null` values disable a day.

```json
{
  "device_id": "lumalou_device_id",
  "monday": "19:30",
  "tuesday": "19:30",
  "wednesday": "19:30",
  "thursday": "19:30",
  "friday": "20:00",
  "saturday": "20:00",
  "sunday": "19:30"
}
```

### Set Ready to Rise alarms

`lumalou.set_ready_to_rise_alarms` configures the alarm mode for each weekday
and the alarm sound effect. Supported modes are `INACTIVE`, `ACTIVE`, and
`AFTER_1` through `AFTER_120`, in 15-minute increments after `AFTER_1`. In
Home Assistant, choose the alarm sound from the **Alarm sound** dropdown
(`Alarm 1`–`Alarm 16`). These names identify the 16 sound slots; the integration
maps them to IDs `0`–`15` (`Alarm 1` is ID `0`). Numeric IDs remain accepted in
service calls.

```json
{
  "device_id": "lumalou_device_id",
  "monday": "ACTIVE",
  "tuesday": "ACTIVE",
  "wednesday": "ACTIVE",
  "thursday": "ACTIVE",
  "friday": "ACTIVE",
  "saturday": "AFTER_30",
  "sunday": "INACTIVE",
  "sfx": "Alarm 4"
}
```

Omitted weekdays default to `INACTIVE`, and omitted `sfx` defaults to
`"Alarm 1"` (ID `0`).

## Debug logging

To collect the Lumalou, BLE connection, polling, and command details:

```yaml
logger:
  default: info
  logs:
    custom_components.lumalou: debug
    lumalou: debug
    bleak: debug
    bleak_retry_connector: debug
```

Restart Home Assistant after enabling this configuration. To include diagnostics
for later analysis, download the full Home Assistant log rather than copying only
messages shown in the Logbook.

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
