"""Binary sensor platform for Lumalou."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity


@dataclass(frozen=True, kw_only=True)
class LumalouBinarySensorDescription:
    """Describe a boolean status reported by Lumalou."""

    key: str
    name: str
    unique_suffix: str
    device_class: BinarySensorDeviceClass | None = None


_BINARY_SENSORS: tuple[LumalouBinarySensorDescription, ...] = (
    LumalouBinarySensorDescription(
        key="napTimeStatus",
        name="Nap timer",
        unique_suffix="nap_active",
    ),
    LumalouBinarySensorDescription(
        key="alarmExecuting",
        name="Alarm ringing",
        unique_suffix="alarm_executing",
        device_class=BinarySensorDeviceClass.SOUND,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Lumalou binary sensors."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        LumalouBinarySensor(coordinator, address, description)
        for description in _BINARY_SENSORS
    )


class LumalouBinarySensor(LumalouEntity, BinarySensorEntity):
    """Report a boolean state from Lumalou."""

    def __init__(
        self,
        coordinator: LumalouCoordinator,
        address: str,
        description: LumalouBinarySensorDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, address)
        self._description = description
        self._attr_unique_id = f"{address.casefold()}_{description.unique_suffix}"
        self._attr_name = description.name
        self._attr_device_class = description.device_class

    @property
    def is_on(self) -> bool:
        """Return whether the binary state is active."""
        return bool(self.coordinator.data[self._description.key])
