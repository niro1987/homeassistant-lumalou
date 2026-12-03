"""Bluetooth connection and state updates for Lumalou."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import timedelta
from typing import Any

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

import lumalou
import lumalou.client as lumalou_client
from lumalou import LumalouClient

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL = timedelta(seconds=30)
TIME_SYNC_INTERVAL = timedelta(hours=24)


class _HomeAssistantBleakClient:
    """Use Home Assistant's retry-aware connector for the Lumalou library."""

    def __init__(self, device: BLEDevice) -> None:
        """Store the device for connection through Home Assistant."""
        self._device = device
        self._client: BleakClient | None = None

    async def connect(self) -> None:
        """Connect with Home Assistant's Bluetooth retry handling."""
        self._client = await establish_connection(
            BleakClientWithServiceCache,
            self._device,
            self._device.name or "Lumalou",
        )

    def __getattr__(self, name: str) -> Any:
        """Delegate GATT operations to the connected Bleak client."""
        if self._client is None:
            raise AttributeError(name)
        return getattr(self._client, name)


# lumalou 0.2.0 hard-codes BleakClient and has no client-factory option.
lumalou_client.BleakClient = _HomeAssistantBleakClient

_LIBRARY_ERRORS = (lumalou.LumalouError,) if hasattr(lumalou, "LumalouError") else ()


class LumalouCoordinator(DataUpdateCoordinator[dict]):
    """Manage a Lumalou BLE connection and its state."""

    def __init__(self, hass: HomeAssistant, address: str) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.address = address
        self.client: LumalouClient | None = None
        self._command_lock = asyncio.Lock()
        self._state_generation = 0
        self._last_time_sync: float | None = None

    def _state_received(self, state: dict) -> None:
        """Track actual state notifications separately from cached timeout results."""
        self._state_generation += 1

    async def _async_connect(self) -> LumalouClient:
        """Connect through Home Assistant's Bluetooth adapter management."""
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            raise HomeAssistantError(
                "Bluetooth device is not currently reachable. Check its address "
                "and ensure a connectable Bluetooth adapter is nearby."
            )

        self.client = LumalouClient(device, on_state=self._state_received)
        await self.client.connect()
        await self._async_sync_client_time(self.client)
        return self.client

    async def _async_sync_client_time(self, client: LumalouClient) -> None:
        """Sync time and record when the successful sync occurred."""
        await client.sync_time(dt_util.now())
        self._last_time_sync = time.monotonic()

    async def _async_update_data(self) -> dict:
        """Fetch a fresh device state."""
        try:
            async with self._command_lock:
                client = self.client
                if client is None or not client.connected:
                    client = await self._async_connect()
                elif (
                    self._last_time_sync is None
                    or time.monotonic() - self._last_time_sync
                    >= TIME_SYNC_INTERVAL.total_seconds()
                ):
                    await self._async_sync_client_time(client)
                state_generation = self._state_generation
                state = await client.request_state(timeout=10)
                if self._state_generation == state_generation:
                    raise UpdateFailed("Lumalou did not return a fresh state")
        except (
            BleakError,
            HomeAssistantError,
            OSError,
            TimeoutError,
        ) + _LIBRARY_ERRORS as err:
            raise UpdateFailed(f"Unable to communicate with Lumalou: {err}") from err
        if state is None:
            raise UpdateFailed("Lumalou did not return its state")
        return state

    async def async_send(self, command: bytes) -> None:
        """Send a library command and refresh the reported state."""
        await self.async_send_sequence(command)

    async def async_send_sequence(
        self,
        *commands: bytes,
        refresh: bool = True,
        optimistic_state: dict[str, Any] | None = None,
    ) -> None:
        """Send related commands, optionally publish state, then refresh."""
        async with self._command_lock:
            client = self.client
            if client is None or not client.connected:
                client = await self._async_connect()
            for command in commands:
                await client.send(command)
            if optimistic_state is not None:
                if self.data is None:
                    raise UpdateFailed("Lumalou state is not available")
                self.async_set_updated_data({**self.data, **optimistic_state})
        if refresh:
            await self.async_request_refresh()

    async def async_sync_time(self) -> None:
        """Sync the device clock to Home Assistant's local time."""
        async with self._command_lock:
            client = self.client
            if client is None or not client.connected:
                client = await self._async_connect()
            else:
                await self._async_sync_client_time(client)

    async def async_shutdown(self) -> None:
        """Close the active BLE session."""
        if self.client is not None:
            await self.client.disconnect()
            self.client = None
