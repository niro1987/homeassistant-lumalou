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
    """Set up Lumalou action and diagnostic buttons."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]

    routine_buttons = (
        ("Start routine", "start_routine", commands.start_routine_mode()),
        (
            "Complete routine step",
            "routine_complete_task",
            commands.routine_control(RoutineControl.COMPLETE_TASK),
        ),
        (
            "Previous routine step",
            "routine_prev_task",
            commands.routine_control(RoutineControl.PREV_TASK),
        ),
        (
            "Restart routine",
            "routine_restart_sequence",
            commands.routine_control(RoutineControl.RESTART_SEQUENCE),
        ),
        (
            "Complete routine",
            "routine_complete_sequence",
            commands.routine_control(RoutineControl.COMPLETE_SEQUENCE),
        ),
        (
            "Cancel routine",
            "routine_cancel",
            commands.routine_control(RoutineControl.CANCEL),
        ),
    )

    diagnostic_buttons = (
        (
            "Master power on (test)",
            "master_power_on_test",
            commands.set_global_on(True),
        ),
        (
            "Master power off (test)",
            "master_power_off_test",
            commands.set_global_on(False),
        ),
        (
            "Global state lights on (test)",
            "global_state_lights_on_test",
            commands.set_global_state(lights_on=1),
        ),
        (
            "Global state lights off (test)",
            "global_state_lights_off_test",
            commands.set_global_state(lights_on=0),
        ),
        (
            "Cloud backlight off (test)",
            "cloud_backlight_off_test",
            commands.turn_off_backlight(),
        ),
        (
            "LED brightness 0 (test)",
            "led_brightness_0_test",
            commands.set_led_brightness(0),
        ),
        (
            "LED brightness 9 (test)",
            "led_brightness_9_test",
            commands.set_led_brightness(9),
        ),
    )

    async_add_entities(
        [
            LumalouSyncClockButton(coordinator, address),
            *(
                LumalouCommandButton(
                    coordinator, address, name, unique_id, command, entity_category=None
                )
                for name, unique_id, command in routine_buttons
            ),
            *(
                LumalouCommandButton(
                    coordinator,
                    address,
                    name,
                    unique_id,
                    command,
                    entity_category=EntityCategory.CONFIG,
                )
                for name, unique_id, command in diagnostic_buttons
            ),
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


class LumalouCommandButton(LumalouEntity, ButtonEntity):
    """Send one Lumalou command."""

    def __init__(
        self,
        coordinator: LumalouCoordinator,
        address: str,
        name: str,
        unique_id: str,
        command: bytes,
        *,
        entity_category: EntityCategory | None,
    ) -> None:
        """Initialize a command button."""
        super().__init__(coordinator, address)
        self._command = command
        self._attr_unique_id = f"{address.casefold()}_{unique_id}"
        self._attr_name = name
        self._attr_entity_category = entity_category

    async def async_press(self) -> None:
        """Send the configured command."""
        await self.coordinator.async_send(self._command)
