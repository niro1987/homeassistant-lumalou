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
    ClockFormat,
    Color,
    LightDuration,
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
    entity_registry_enabled_default: bool = True


_ENUM_SELECTS: tuple[LumalouEnumSelectDescription, ...] = (
    LumalouEnumSelectDescription(
        key="lightDuration",
        name="Light duration",
        unique_suffix="light_duration",
        enum_cls=LightDuration,
        options_map=_LIGHT_DURATION_OPTIONS,
        command_fn=commands.set_light_duration,
        entity_registry_enabled_default=False,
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


class LumalouClockFormatSelect(LumalouEntity, SelectEntity, RestoreEntity):
    """Select the clock's 12-hour or 24-hour display format."""

    _attr_entity_category: ClassVar[EntityCategory] = EntityCategory.CONFIG
    _attr_options: ClassVar[list[str]] = list(_CLOCK_FORMAT_OPTIONS)

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the clock format selector."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_clock_format"
        self._attr_name = "Clock format"
        self._attr_current_option: str | None = None

    async def async_added_to_hass(self) -> None:
        """Restore the configured clock format and apply it to the device."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state in _CLOCK_FORMAT_OPTIONS:
            option = last_state.state
            clock_format = _CLOCK_FORMAT_OPTIONS[option]
        else:
            clock_format = ClockFormat(self.coordinator.data["clockFormat"])
            option = next(
                option
                for option, value in _CLOCK_FORMAT_OPTIONS.items()
                if value == clock_format
            )
        self._attr_current_option = option
        await self.coordinator.async_set_clock_format(clock_format)

    @property
    def current_option(self) -> str | None:
        """Return the currently configured clock format."""
        if self._attr_current_option is not None:
            return self._attr_current_option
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
        clock_format = _CLOCK_FORMAT_OPTIONS[option]
        await self.coordinator.async_set_clock_format(clock_format)
        self._attr_current_option = option
        self.async_write_ha_state()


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
        self._attr_entity_registry_enabled_default = (
            description.entity_registry_enabled_default
        )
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
