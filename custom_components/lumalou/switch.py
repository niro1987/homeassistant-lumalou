"""Switch platform for Lumalou."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from lumalou import ClockFormat, commands

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity


@dataclass(frozen=True, kw_only=True)
class LumalouSwitchDescription:
    """Describe a boolean Lumalou setting."""

    key: str
    name: str
    unique_suffix: str
    command_fn: Callable[[dict[str, Any], bool], bytes]
    entity_category: EntityCategory | None = EntityCategory.CONFIG


_SWITCHES: tuple[LumalouSwitchDescription, ...] = (
    LumalouSwitchDescription(
        key="clockDisplay",
        name="Clock display",
        unique_suffix="clock_display",
        command_fn=lambda state, on: commands.set_clock_settings(
            on,
            state["clockBrightness"],
            ClockFormat(state["clockFormat"]),
        ),
    ),
    LumalouSwitchDescription(
        key="ready2RiseStatus",
        name="Ready to rise",
        unique_suffix="ready_to_rise",
        command_fn=lambda _state, on: commands.set_r2r_status(on),
    ),
    LumalouSwitchDescription(
        key="routineModeStatus",
        name="Routine mode",
        unique_suffix="routine_mode",
        command_fn=lambda _state, on: commands.set_routine_status(on),
    ),
    LumalouSwitchDescription(
        key="routineMusicStatus",
        name="Routine music",
        unique_suffix="routine_music",
        command_fn=lambda state, on: commands.set_routine_music_status(
            int(on),
            state["taskRewardSfx"],
            state["routineRewardSfx"],
        ),
    ),
    LumalouSwitchDescription(
        key="taskRewardSfx",
        name="Task reward sounds",
        unique_suffix="task_reward_sfx",
        command_fn=lambda state, on: commands.set_routine_music_status(
            state["routineMusicStatus"],
            int(on),
            state["routineRewardSfx"],
        ),
    ),
    LumalouSwitchDescription(
        key="routineRewardSfx",
        name="Routine reward sounds",
        unique_suffix="routine_reward_sfx",
        command_fn=lambda state, on: commands.set_routine_music_status(
            state["routineMusicStatus"],
            state["taskRewardSfx"],
            int(on),
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Lumalou switches."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        LumalouSwitch(coordinator, address, description) for description in _SWITCHES
    )


class LumalouSwitch(LumalouEntity, SwitchEntity):
    """Control a boolean Lumalou setting."""

    _attr_entity_category: ClassVar[EntityCategory | None]

    def __init__(
        self,
        coordinator: LumalouCoordinator,
        address: str,
        description: LumalouSwitchDescription,
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, address)
        self._description = description
        self._attr_unique_id = f"{address.casefold()}_{description.unique_suffix}"
        self._attr_name = description.name
        self._attr_entity_category = description.entity_category

    @property
    def is_on(self) -> bool:
        """Return whether the setting is enabled."""
        return bool(self.coordinator.data[self._description.key])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the setting."""
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the setting."""
        await self._async_set(False)

    async def _async_set(self, on: bool) -> None:
        """Send the updated setting and publish optimistic state."""
        state = self.coordinator.data
        await self.coordinator.async_send_sequence(
            self._description.command_fn(state, on),
            refresh=False,
            optimistic_state={self._description.key: int(on)},
        )
