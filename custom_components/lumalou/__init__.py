"""Lumalou Home Assistant integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from lumalou import Alarm, Song, commands

from .const import DOMAIN
from .coordinator import LumalouCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = (
    Platform.BUTTON,
    Platform.LIGHT,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
)

_DAYS = commands.DAYS

_SERVICE_SET_PLAYLIST = "set_music_playlist"
_SERVICE_SET_DAY_ROUTINE = "set_day_routine"
_SERVICE_SET_R2R_TIMES = "set_ready_to_rise_times"
_SERVICE_SET_SLEEPY_TIMES = "set_sleepy_times"
_SERVICE_SET_R2R_ALARMS = "set_ready_to_rise_alarms"
_SERVICES = (
    _SERVICE_SET_PLAYLIST,
    _SERVICE_SET_DAY_ROUTINE,
    _SERVICE_SET_R2R_TIMES,
    _SERVICE_SET_SLEEPY_TIMES,
    _SERVICE_SET_R2R_ALARMS,
)


def _parse_time_tuple(value: Any) -> tuple[int, int] | None:
    """Parse an HH:MM or HH:MM:SS string (or None) into (hour, minute)."""
    if value is None or value == "":
        return None
    try:
        parsed = cv.time(value)
    except vol.Invalid as err:
        raise ServiceValidationError(f"Invalid time '{value}': {err}") from err
    return (parsed.hour, parsed.minute)


def _parse_song_id(value: Any) -> int:
    """Parse a song integer ID or Song enum name."""
    if isinstance(value, int) and not isinstance(value, bool):
        if 1 <= value <= 18:
            return value
        raise ServiceValidationError(f"Song ID must be between 1 and 18, got {value}")
    if isinstance(value, str):
        normalized = value.strip().upper().replace(" ", "_")
        if normalized in Song.__members__ and Song[normalized] != Song.NO_SONG:
            return int(Song[normalized])
    raise ServiceValidationError(f"Unknown song: {value}")


def _parse_alarm(value: Any) -> Alarm:
    """Parse an Alarm integer ID or enum name."""
    if isinstance(value, int) and not isinstance(value, bool):
        try:
            return Alarm(value)
        except ValueError as err:
            raise ServiceValidationError(f"Invalid alarm value: {value}") from err
    if isinstance(value, str):
        normalized = value.strip().upper().replace(" ", "_")
        if normalized in Alarm.__members__:
            return Alarm[normalized]
    raise ServiceValidationError(f"Unknown alarm value: {value}")


def _resolve_coordinators(
    hass: HomeAssistant, call: ServiceCall
) -> list[LumalouCoordinator]:
    """Resolve target Lumalou coordinators from a service call."""
    coordinators: dict[str, LumalouCoordinator] = hass.data.get(DOMAIN, {})
    if not coordinators:
        raise ServiceValidationError("No Lumalou devices are configured.")

    device_ids = call.data.get("device_id")
    if not device_ids:
        if len(coordinators) == 1:
            return list(coordinators.values())
        raise ServiceValidationError(
            "Multiple Lumalou devices are configured; specify a target device."
        )

    if isinstance(device_ids, str):
        device_ids = [device_ids]

    dev_reg = dr.async_get(hass)
    resolved: list[LumalouCoordinator] = []
    for device_id in device_ids:
        device = dev_reg.async_get(device_id)
        if device is None:
            continue
        for entry_id in device.config_entries:
            if entry_id in coordinators and coordinators[entry_id] not in resolved:
                resolved.append(coordinators[entry_id])

    if not resolved:
        raise ServiceValidationError("No matching Lumalou device found for target.")
    return resolved


def _weekly_times_schema() -> vol.Schema:
    """Build a schema accepting optional per-day times (Sunday first)."""
    return vol.Schema(
        {
            vol.Optional("device_id"): vol.Any(str, [str]),
            **{vol.Optional(day): vol.Any(None, str) for day in _DAYS},
        }
    )


def _register_services(hass: HomeAssistant) -> None:
    """Register Lumalou domain services."""

    async def handle_set_playlist(call: ServiceCall) -> None:
        songs = [_parse_song_id(item) for item in call.data["songs"]]
        command = commands.set_music_playlist(songs)
        for coordinator in _resolve_coordinators(hass, call):
            await coordinator.async_send_sequence(command, refresh=False)

    async def handle_set_day_routine(call: ServiceCall) -> None:
        day = call.data["day"].lower()
        time_tuple = _parse_time_tuple(call.data.get("time"))
        steps = call.data["steps"]
        try:
            command = commands.set_day_routine(day, time_tuple, steps)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        for coordinator in _resolve_coordinators(hass, call):
            await coordinator.async_send_sequence(command, refresh=False)

    async def handle_set_r2r_times(call: ServiceCall) -> None:
        times = [_parse_time_tuple(call.data.get(day)) for day in _DAYS]
        command = commands.set_r2r_times(times)
        for coordinator in _resolve_coordinators(hass, call):
            await coordinator.async_send_sequence(command, refresh=False)

    async def handle_set_sleepy_times(call: ServiceCall) -> None:
        times = [_parse_time_tuple(call.data.get(day)) for day in _DAYS]
        command = commands.set_sleepy_times(times)
        for coordinator in _resolve_coordinators(hass, call):
            await coordinator.async_send_sequence(command, refresh=False)

    async def handle_set_r2r_alarms(call: ServiceCall) -> None:
        per_day = [_parse_alarm(call.data.get(day, Alarm.INACTIVE)) for day in _DAYS]
        sfx = call.data.get("sfx", 0)
        command = commands.set_r2r_alarms(per_day, sfx)
        for coordinator in _resolve_coordinators(hass, call):
            await coordinator.async_send_sequence(command, refresh=False)

    if not hass.services.has_service(DOMAIN, _SERVICE_SET_PLAYLIST):
        hass.services.async_register(
            DOMAIN,
            _SERVICE_SET_PLAYLIST,
            handle_set_playlist,
            schema=vol.Schema(
                {
                    vol.Optional("device_id"): vol.Any(str, [str]),
                    vol.Required("songs"): vol.All(list, vol.Length(max=12)),
                }
            ),
        )

    if not hass.services.has_service(DOMAIN, _SERVICE_SET_DAY_ROUTINE):
        hass.services.async_register(
            DOMAIN,
            _SERVICE_SET_DAY_ROUTINE,
            handle_set_day_routine,
            schema=vol.Schema(
                {
                    vol.Optional("device_id"): vol.Any(str, [str]),
                    vol.Required("day"): vol.In(_DAYS),
                    vol.Optional("time"): vol.Any(None, str),
                    vol.Required("steps"): [
                        [vol.All(vol.Coerce(int), vol.Range(min=1, max=11))]
                    ],
                }
            ),
        )

    if not hass.services.has_service(DOMAIN, _SERVICE_SET_R2R_TIMES):
        hass.services.async_register(
            DOMAIN,
            _SERVICE_SET_R2R_TIMES,
            handle_set_r2r_times,
            schema=_weekly_times_schema(),
        )

    if not hass.services.has_service(DOMAIN, _SERVICE_SET_SLEEPY_TIMES):
        hass.services.async_register(
            DOMAIN,
            _SERVICE_SET_SLEEPY_TIMES,
            handle_set_sleepy_times,
            schema=_weekly_times_schema(),
        )

    if not hass.services.has_service(DOMAIN, _SERVICE_SET_R2R_ALARMS):
        hass.services.async_register(
            DOMAIN,
            _SERVICE_SET_R2R_ALARMS,
            handle_set_r2r_alarms,
            schema=vol.Schema(
                {
                    vol.Optional("device_id"): vol.Any(str, [str]),
                    **{
                        vol.Optional(day, default="INACTIVE"): vol.Any(int, str)
                        for day in _DAYS
                    },
                    vol.Optional("sfx", default=0): vol.All(
                        vol.Coerce(int), vol.Range(min=0, max=15)
                    ),
                }
            ),
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a Lumalou device from a config entry."""
    address = entry.data[CONF_ADDRESS]
    _LOGGER.debug(
        "Setting up Lumalou config entry: entry_id=%s address=%s",
        entry.entry_id,
        address,
    )
    coordinator = LumalouCoordinator(hass, address)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(coordinator.async_shutdown)
    _register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _LOGGER.debug(
        "Lumalou config entry setup complete: entry_id=%s address=%s",
        entry.entry_id,
        address,
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Lumalou config entry."""
    _LOGGER.debug(
        "Unloading Lumalou config entry: entry_id=%s address=%s",
        entry.entry_id,
        entry.data[CONF_ADDRESS],
    )
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    hass.data[DOMAIN].pop(entry.entry_id)
    if not hass.data[DOMAIN]:
        for service in _SERVICES:
            hass.services.async_remove(DOMAIN, service)
    return True
