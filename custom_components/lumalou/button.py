"""Button platform for Lumalou."""

from __future__ import annotations

from typing import ClassVar

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from lumalou import RoutineControl, commands

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Lumalou buttons."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        [
            LumalouSyncClockButton(coordinator, address),
            LumalouCompleteRoutineTaskButton(coordinator, address),
            LumalouToggleReadyToRiseButton(coordinator, address),
        ]
    )


class LumalouSyncClockButton(LumalouEntity, ButtonEntity):
    """Sync the Lumalou clock to Home Assistant's current time."""

    _attr_entity_category: ClassVar[EntityCategory] = EntityCategory.CONFIG

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the sync clock button."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_sync_clock"
        self._attr_name = "Sync clock"

    async def async_press(self) -> None:
        """Sync the device clock."""
        await self.coordinator.async_sync_time()


class LumalouCompleteRoutineTaskButton(LumalouEntity, ButtonEntity):
    """Complete the current routine task and progress the routine."""

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the complete routine task button."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_complete_routine_task"
        self._attr_name = "Complete routine task"

    async def async_press(self) -> None:
        """Complete the current routine task."""
        await self.coordinator.async_send(
            commands.routine_control(RoutineControl.COMPLETE_TASK)
        )


class LumalouToggleReadyToRiseButton(LumalouEntity, ButtonEntity):
    """Toggle the Ready to Rise star light like the device remote."""

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the Ready to Rise button."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_toggle_ready_to_rise"
        self._attr_name = "Toggle Ready to Rise"

    async def async_press(self) -> None:
        """Toggle the Ready to Rise status."""
        ready_to_rise = not bool(self.coordinator.data["ready2RiseStatus"])
        await self.coordinator.async_send_sequence(
            commands.set_r2r_status(ready_to_rise),
            refresh=False,
            optimistic_state={"ready2RiseStatus": int(ready_to_rise)},
        )
