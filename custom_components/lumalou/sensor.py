"""Sensor platform for Lumalou."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from lumalou import Alarm, OperationMode, Stage

from .const import DOMAIN
from .coordinator import LumalouCoordinator
from .entity import LumalouEntity


def _format_enum_name(member: IntEnum) -> str:
    """Format an IntEnum member name for display."""
    return member.name.replace("_", " ").title()


@dataclass(frozen=True, kw_only=True)
class LumalouEnumSensorDescription:
    """Describe an enum-backed Lumalou sensor."""

    key: str
    name: str
    unique_suffix: str
    enum_cls: type[IntEnum]
    entity_category: EntityCategory | None = None


_SENSORS: tuple[LumalouEnumSensorDescription, ...] = (
    LumalouEnumSensorDescription(
        key="operationMode",
        name="Operation mode",
        unique_suffix="operation_mode",
        enum_cls=OperationMode,
    ),
    LumalouEnumSensorDescription(
        key="currentStage",
        name="Current stage",
        unique_suffix="current_stage",
        enum_cls=Stage,
    ),
    LumalouEnumSensorDescription(
        key="ready2RiseAlarmStatus",
        name="Ready to rise alarm status",
        unique_suffix="r2r_alarm_status",
        enum_cls=Alarm,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Lumalou sensors."""
    coordinator: LumalouCoordinator = hass.data[DOMAIN][entry.entry_id]
    address = entry.data[CONF_ADDRESS]
    async_add_entities(
        LumalouEnumSensor(coordinator, address, description) for description in _SENSORS
    )


class LumalouEnumSensor(LumalouEntity, SensorEntity):
    """Report a Lumalou enum state."""

    _attr_device_class: ClassVar[SensorDeviceClass] = SensorDeviceClass.ENUM

    def __init__(
        self,
        coordinator: LumalouCoordinator,
        address: str,
        description: LumalouEnumSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, address)
        self._description = description
        self._attr_unique_id = f"{address.casefold()}_{description.unique_suffix}"
        self._attr_name = description.name
        self._attr_entity_category = description.entity_category
        self._attr_options = [_format_enum_name(item) for item in description.enum_cls]

    @property
    def native_value(self) -> str | None:
        """Return the current enum label."""
        try:
            member = self._description.enum_cls(
                self.coordinator.data[self._description.key]
            )
        except ValueError:
            return None
        return _format_enum_name(member)
