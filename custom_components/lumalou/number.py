"""Number platform for Lumalou."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from lumalou import ClockFormat, commands

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity


@dataclass(frozen=True, kw_only=True)
class LumalouNumberDescription:
    """Describe an integer Lumalou setting."""

    key: str
    name: str
    unique_suffix: str
    min_value: float
    max_value: float
    step: float
    command_fn: Callable[[dict[str, Any], int], bytes]


_NUMBERS: tuple[LumalouNumberDescription, ...] = (
    LumalouNumberDescription(
        key="clockBrightness",
        name="Clock brightness",
        unique_suffix="clock_brightness",
        min_value=0,
        max_value=9,
        step=1,
        command_fn=lambda state, value: commands.set_clock_settings(
            bool(state["clockDisplay"]),
            value,
            ClockFormat(state["clockFormat"]),
        ),
    ),
    LumalouNumberDescription(
        key="routineVolume",
        name="Routine volume",
        unique_suffix="routine_volume",
        min_value=0,
        max_value=9,
        step=1,
        command_fn=lambda _state, value: commands.set_routine_volume(value),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Lumalou number entities."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        LumalouNumber(coordinator, address, description) for description in _NUMBERS
    )


class LumalouNumber(LumalouEntity, NumberEntity):
    """Control a numeric Lumalou setting."""

    _attr_entity_category: ClassVar[EntityCategory] = EntityCategory.CONFIG
    _attr_mode: ClassVar[NumberMode] = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: LumalouCoordinator,
        address: str,
        description: LumalouNumberDescription,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, address)
        self._description = description
        self._attr_unique_id = f"{address.casefold()}_{description.unique_suffix}"
        self._attr_name = description.name
        self._attr_native_min_value = description.min_value
        self._attr_native_max_value = description.max_value
        self._attr_native_step = description.step

    @property
    def native_value(self) -> float:
        """Return the current value."""
        return float(self.coordinator.data[self._description.key])

    async def async_set_native_value(self, value: float) -> None:
        """Update the setting."""
        int_value = round(value)
        state = self.coordinator.data
        await self.coordinator.async_send_sequence(
            self._description.command_fn(state, int_value),
            refresh=False,
            optimistic_state={self._description.key: int_value},
        )
