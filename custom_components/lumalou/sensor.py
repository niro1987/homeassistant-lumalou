"""Sensor platform for Lumalou."""

from __future__ import annotations

from typing import ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from lumalou import OperationMode

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity


def _format_operation_mode(mode: OperationMode) -> str:
    """Format an operation mode for display."""
    return mode.name.replace("_", " ").title()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Lumalou operation mode sensor."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [LumalouOperationModeSensor(coordinator, entry.data[CONF_ADDRESS])]
    )


class LumalouOperationModeSensor(LumalouEntity, SensorEntity):
    """Report the current Lumalou operation mode."""

    _attr_device_class: ClassVar[SensorDeviceClass] = SensorDeviceClass.ENUM
    _attr_entity_category: ClassVar[EntityCategory] = EntityCategory.DIAGNOSTIC
    _attr_name = "Operation mode"
    _attr_options: ClassVar[list[str]] = [
        _format_operation_mode(mode) for mode in OperationMode
    ]

    def __init__(self, coordinator: LumalouCoordinator, address: str) -> None:
        """Initialize the operation mode sensor."""
        super().__init__(coordinator, address)
        self._attr_unique_id = f"{address.casefold()}_operation_mode"

    @property
    def native_value(self) -> str | None:
        """Return the current operation mode label."""
        try:
            mode = OperationMode(self.coordinator.data["operationMode"])
        except ValueError:
            return None
        return _format_operation_mode(mode)
