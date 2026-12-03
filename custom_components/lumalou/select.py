"""Select platform for Lumalou."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, ClassVar

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from lumalou import (
    Alarm,
    ClockFormat,
    Color,
    LightDuration,
    NapDuration,
    PlaylistDuration,
    commands,
)

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity

_COLOR_OPTIONS = {color.name.replace("_", " ").title(): color for color in Color}
_CLOCK_FORMAT_OPTIONS = {
    "12-hour (AM/PM)": ClockFormat.H12,
    "24-hour": ClockFormat.H24,
}
_LIGHT_DURATION_OPTIONS = {
    "1 minute": LightDuration.MIN_1,
    "15 minutes": LightDuration.MIN_15,
    "30 minutes": LightDuration.MIN_30,
    "60 minutes": LightDuration.MIN_60,
    "90 minutes": LightDuration.MIN_90,
    "Continuous": LightDuration.CONTINUOUS,
}
_PLAYLIST_DURATION_OPTIONS = {
    "1 minute": PlaylistDuration.MIN_1,
    "15 minutes": PlaylistDuration.MIN_15,
    "30 minutes": PlaylistDuration.MIN_30,
    "60 minutes": PlaylistDuration.MIN_60,
    "90 minutes": PlaylistDuration.MIN_90,
    "120 minutes": PlaylistDuration.MIN_120,
    "Continuous": PlaylistDuration.CONTINUOUS,
}
_NAP_DURATION_OPTIONS = {
    "Inactive": NapDuration.INACTIVE,
    "1 minute": NapDuration.MIN_1,
    "15 minutes": NapDuration.MIN_15,
    "30 minutes": NapDuration.MIN_30,
    "45 minutes": NapDuration.MIN_45,
    "60 minutes": NapDuration.MIN_60,
    "75 minutes": NapDuration.MIN_75,
    "90 minutes": NapDuration.MIN_90,
    "105 minutes": NapDuration.MIN_105,
    "120 minutes": NapDuration.MIN_120,
    "150 minutes": NapDuration.MIN_150,
    "180 minutes": NapDuration.MIN_180,
}
_ALARM_OPTIONS = {
    "Inactive": Alarm.INACTIVE,
    "Active (no delay)": Alarm.ACTIVE,
    "After 1 minute": Alarm.AFTER_1,
    "After 15 minutes": Alarm.AFTER_15,
    "After 30 minutes": Alarm.AFTER_30,
    "After 45 minutes": Alarm.AFTER_45,
    "After 60 minutes": Alarm.AFTER_60,
    "After 75 minutes": Alarm.AFTER_75,
    "After 90 minutes": Alarm.AFTER_90,
    "After 105 minutes": Alarm.AFTER_105,
    "After 120 minutes": Alarm.AFTER_120,
}


@dataclass(frozen=True, kw_only=True)
class LumalouEnumSelectDescription:
    """Describe a state-backed enum selector."""

    key: str
    name: str
    unique_suffix: str
    enum_cls: type[IntEnum]
    options_map: dict[str, IntEnum]
    command_fn: Callable[[IntEnum], bytes]
    entity_category: EntityCategory | None = EntityCategory.CONFIG
    optimistic_fn: Callable[[IntEnum], dict[str, Any]] | None = None


_ENUM_SELECTS: tuple[LumalouEnumSelectDescription, ...] = (
    LumalouEnumSelectDescription(
        key="lightDuration",
        name="Light duration",
        unique_suffix="light_duration",
        enum_cls=LightDuration,
        options_map=_LIGHT_DURATION_OPTIONS,
        command_fn=commands.set_light_duration,
    ),
    LumalouEnumSelectDescription(
        key="playlistDuration",
        name="Playlist duration",
        unique_suffix="playlist_duration",
        enum_cls=PlaylistDuration,
        options_map=_PLAYLIST_DURATION_OPTIONS,
        command_fn=commands.set_playlist_duration,
    ),
    LumalouEnumSelectDescription(
        key="napDuration",
        name="Nap timer",
        unique_suffix="nap_duration",
        enum_cls=NapDuration,
        options_map=_NAP_DURATION_OPTIONS,
        command_fn=commands.start_nap,
        entity_category=None,
        optimistic_fn=lambda duration: {
            "napDuration": int(duration),
            "napTimeStatus": 0 if duration == NapDuration.INACTIVE else 1,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Lumalou selectors."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        [
            LumalouColorSelect(coordinator, address),
            LumalouClockFormatSelect(coordinator, address),
            LumalouNapAlarmSelect(coordinator, address),
            *(
                LumalouEnumSelect(coordinator, address, description)
                for description in _ENUM_SELECTS
            ),
        ]
    )


class LumalouColorSelect(LumalouEntity, SelectEntity):
    """Select the Lumalou light color."""

    _attr_options: ClassVar[list[str]] = list(_COLOR_OPTIONS)

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the selector."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_light_color"
        self._attr_name = "Light color"

    @property
    def current_option(self) -> str | None:
        """Return the currently selected color."""
        try:
            color = Color(self.coordinator.data["lightColor"])
        except ValueError:
            return None
        return color.name.replace("_", " ").title()

    async def async_select_option(self, option: str) -> None:
        """Set the light color."""
        color = _COLOR_OPTIONS[option]
        await self.coordinator.async_send_sequence(
            commands.set_light_color(color),
            refresh=False,
            optimistic_state={"lightColor": int(color)},
        )


class LumalouClockFormatSelect(LumalouEntity, SelectEntity):
    """Select the clock's 12-hour or 24-hour display format."""

    _attr_entity_category: ClassVar[EntityCategory] = EntityCategory.CONFIG
    _attr_options: ClassVar[list[str]] = list(_CLOCK_FORMAT_OPTIONS)

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the clock format selector."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_clock_format"
        self._attr_name = "Clock format"

    @property
    def current_option(self) -> str | None:
        """Return the currently configured clock format."""
        try:
            clock_format = ClockFormat(self.coordinator.data["clockFormat"])
        except ValueError:
            return None
        return next(
            (
                option
                for option, value in _CLOCK_FORMAT_OPTIONS.items()
                if value == clock_format
            ),
            None,
        )

    async def async_select_option(self, option: str) -> None:
        """Set the clock format without changing its display or brightness."""
        state = self.coordinator.data
        clock_format = _CLOCK_FORMAT_OPTIONS[option]
        await self.coordinator.async_send_sequence(
            commands.set_clock_settings(
                bool(state["clockDisplay"]),
                state["clockBrightness"],
                clock_format,
            ),
            refresh=False,
            optimistic_state={"clockFormat": int(clock_format)},
        )


class LumalouEnumSelect(LumalouEntity, SelectEntity):
    """Select an enum setting backed by GLOBAL_STATE."""

    def __init__(
        self,
        coordinator: LumalouCoordinator,
        address: str,
        description: LumalouEnumSelectDescription,
    ) -> None:
        """Initialize the selector."""
        super().__init__(coordinator, address)
        self._description = description
        self._attr_unique_id = f"{address.casefold()}_{description.unique_suffix}"
        self._attr_name = description.name
        self._attr_entity_category = description.entity_category
        self._attr_options = list(description.options_map)

    @property
    def current_option(self) -> str | None:
        """Return the currently active option."""
        try:
            member = self._description.enum_cls(
                self.coordinator.data[self._description.key]
            )
        except ValueError:
            return None
        return next(
            (
                option
                for option, value in self._description.options_map.items()
                if value == member
            ),
            None,
        )

    async def async_select_option(self, option: str) -> None:
        """Send the selected enum value to the device."""
        member = self._description.options_map[option]
        optimistic = (
            self._description.optimistic_fn(member)
            if self._description.optimistic_fn is not None
            else {self._description.key: int(member)}
        )
        await self.coordinator.async_send_sequence(
            self._description.command_fn(member),
            refresh=False,
            optimistic_state=optimistic,
        )


class LumalouNapAlarmSelect(LumalouEntity, SelectEntity, RestoreEntity):
    """Configure the nap-time alarm delay (not reported in GLOBAL_STATE)."""

    _attr_entity_category: ClassVar[EntityCategory] = EntityCategory.CONFIG
    _attr_options: ClassVar[list[str]] = list(_ALARM_OPTIONS)

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the nap alarm selector."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_nap_alarm"
        self._attr_name = "Nap alarm"
        self._attr_current_option: str | None = None

    async def async_added_to_hass(self) -> None:
        """Restore the last selected nap alarm option across restarts."""
        await super().async_added_to_hass()
        if (
            last_state := await self.async_get_last_state()
        ) is not None and last_state.state in _ALARM_OPTIONS:
            self._attr_current_option = last_state.state

    async def async_select_option(self, option: str) -> None:
        """Send the nap alarm setting to the device."""
        alarm = _ALARM_OPTIONS[option]
        await self.coordinator.async_send_sequence(
            commands.set_nap_alarm(alarm),
            refresh=False,
        )
        self._attr_current_option = option
        self.async_write_ha_state()
