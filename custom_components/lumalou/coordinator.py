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
from lumalou import ClockFormat, LumalouClient, commands

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL = timedelta(seconds=30)
TIME_SYNC_INTERVAL = timedelta(hours=1)


class _HomeAssistantBleakClient:
    """Use Home Assistant's retry-aware connector for the Lumalou library."""

    def __init__(self, device: BLEDevice) -> None:
        """Store the device for connection through Home Assistant."""
        self._device = device
        self._client: BleakClient | None = None

    async def connect(self) -> None:
        """Connect with Home Assistant's Bluetooth retry handling."""
        started = time.monotonic()
        _LOGGER.debug(
            "BLE connecting: address=%s name=%r details=%r",
            self._device.address,
            self._device.name,
            getattr(self._device, "details", None),
        )
        self._client = await establish_connection(
            BleakClientWithServiceCache,
            self._device,
            self._device.name or "Lumalou",
        )
        _LOGGER.debug(
            "BLE connected after %.3fs: address=%s name=%r",
            time.monotonic() - started,
            self._device.address,
            self._device.name,
        )

    async def disconnect(self) -> None:
        """Disconnect and log the underlying BLE client state."""
        if self._client is None:
            _LOGGER.debug("BLE disconnect requested but no client exists")
            return
        _LOGGER.debug("BLE disconnecting: address=%s", self._device.address)
        await self._client.disconnect()
        _LOGGER.debug("BLE disconnected: address=%s", self._device.address)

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
        self._clock_format: ClockFormat | None = None
        _LOGGER.debug("Coordinator initialized: address=%s", address)

    def _state_received(self, state: dict) -> None:
        """Track actual state notifications separately from cached timeout results."""
        self._state_generation += 1
        _LOGGER.debug(
            "Lumalou state notification: generation=%d state=%r",
            self._state_generation,
            state,
        )

    async def _async_connect(self) -> LumalouClient:
        """Connect through Home Assistant's Bluetooth adapter management."""
        started = time.monotonic()
        _LOGGER.debug("Lumalou connection requested: address=%s", self.address)
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            _LOGGER.debug(
                "No connectable BLE device found: address=%s",
                self.address,
            )
            raise HomeAssistantError(
                "Bluetooth device is not currently reachable. Check its address "
                "and ensure a connectable Bluetooth adapter is nearby."
            )

        self.client = LumalouClient(device, on_state=self._state_received)
        await self.client.connect()
        _LOGGER.debug(
            "Lumalou library connected after %.3fs: address=%s",
            time.monotonic() - started,
            self.address,
        )
        await self._async_sync_client_time(self.client)
        return self.client

    async def _async_sync_client_time(self, client: LumalouClient) -> None:
        """Sync time and record when the successful sync occurred."""
        now = dt_util.now()
        started = time.monotonic()
        _LOGGER.debug(
            "Clock sync started: address=%s time=%s",
            self.address,
            now.isoformat(),
        )
        await client.sync_time(now)
        if self._clock_format is not None and self.data is not None:
            _LOGGER.debug(
                "Restoring configured clock format after time sync: "
                "address=%s format=%s",
                self.address,
                self._clock_format.name,
            )
            await client.send(
                commands.set_clock_settings(
                    bool(self.data["clockDisplay"]),
                    self.data["clockBrightness"],
                    self._clock_format,
                )
            )
        self._last_time_sync = time.monotonic()
        _LOGGER.debug(
            "Clock sync completed after %.3fs: address=%s time=%s",
            time.monotonic() - started,
            self.address,
            now.isoformat(),
        )

    async def async_set_clock_format(self, clock_format: ClockFormat) -> None:
        """Set and retain the configured clock format."""
        self._clock_format = clock_format
        if self.data is None:
            raise UpdateFailed("Lumalou state is not available")
        _LOGGER.debug(
            "Setting configured clock format: address=%s format=%s",
            self.address,
            clock_format.name,
        )
        await self.async_send_sequence(
            commands.set_clock_settings(
                bool(self.data["clockDisplay"]),
                self.data["clockBrightness"],
                clock_format,
            ),
            refresh=False,
            optimistic_state={"clockFormat": int(clock_format)},
        )

    async def _async_update_data(self) -> dict:
        """Fetch a fresh device state."""
        started = time.monotonic()
        was_connected = self.client is not None and self.client.connected
        _LOGGER.debug(
            "State poll started: address=%s was_connected=%s",
            self.address,
            was_connected,
        )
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
                _LOGGER.debug(
                    "Requesting fresh Lumalou state: address=%s generation=%d timeout=10s",
                    self.address,
                    state_generation,
                )
                state = await client.request_state(timeout=10)
                if self._state_generation == state_generation:
                    _LOGGER.error(
                        "Fresh-state notification missing; coordinator update will fail: "
                        "address=%s generation=%d elapsed=%.3fs",
                        self.address,
                        state_generation,
                        time.monotonic() - started,
                    )
                    raise UpdateFailed("Lumalou did not return a fresh state")
        except (
            BleakError,
            HomeAssistantError,
            OSError,
            TimeoutError,
        ) + _LIBRARY_ERRORS as err:
            _LOGGER.exception(
                "State poll communication failure after %.3fs: address=%s was_connected=%s",
                time.monotonic() - started,
                self.address,
                was_connected,
            )
            raise UpdateFailed(f"Unable to communicate with Lumalou: {err}") from err
        if state is None:
            _LOGGER.error(
                "State poll returned None after %.3fs: address=%s",
                time.monotonic() - started,
                self.address,
            )
            raise UpdateFailed("Lumalou did not return its state")
        _LOGGER.debug(
            "State poll completed after %.3fs: address=%s state=%r",
            time.monotonic() - started,
            self.address,
            state,
        )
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
        started = time.monotonic()
        _LOGGER.debug(
            "Command sequence started: address=%s count=%d refresh=%s "
            "optimistic_state=%r",
            self.address,
            len(commands),
            refresh,
            optimistic_state,
        )
        async with self._command_lock:
            client = self.client
            if client is None or not client.connected:
                client = await self._async_connect()
            for index, command in enumerate(commands, start=1):
                _LOGGER.debug(
                    "Sending Lumalou command %d/%d: address=%s length=%d hex=%s",
                    index,
                    len(commands),
                    self.address,
                    len(command),
                    command.hex(),
                )
                try:
                    await client.send(command)
                except (BleakError, HomeAssistantError, OSError, TimeoutError) + _LIBRARY_ERRORS:
                    _LOGGER.exception(
                        "Lumalou command %d/%d failed after %.3fs: address=%s "
                        "length=%d hex=%s",
                        index,
                        len(commands),
                        time.monotonic() - started,
                        self.address,
                        len(command),
                        command.hex(),
                    )
                    raise
                _LOGGER.debug(
                    "Lumalou command %d/%d sent: address=%s elapsed=%.3fs",
                    index,
                    len(commands),
                    self.address,
                    time.monotonic() - started,
                )
            if optimistic_state is not None:
                if self.data is None:
                    _LOGGER.error("Cannot publish optimistic state: coordinator data is None")
                    raise UpdateFailed("Lumalou state is not available")
                self.async_set_updated_data({**self.data, **optimistic_state})
                _LOGGER.debug(
                    "Published optimistic state: address=%s state=%r",
                    self.address,
                    optimistic_state,
                )
        if refresh:
            _LOGGER.debug(
                "Requesting refresh after command sequence: address=%s elapsed=%.3fs",
                self.address,
                time.monotonic() - started,
            )
            await self.async_request_refresh()
        _LOGGER.debug(
            "Command sequence completed: address=%s elapsed=%.3fs",
            self.address,
            time.monotonic() - started,
        )

    async def async_sync_time(self) -> None:
        """Sync the device clock to Home Assistant's local time."""
        _LOGGER.debug("Manual clock sync requested: address=%s", self.address)
        async with self._command_lock:
            client = self.client
            if client is None or not client.connected:
                client = await self._async_connect()
            else:
                await self._async_sync_client_time(client)

    async def async_shutdown(self) -> None:
        """Close the active BLE session."""
        if self.client is not None:
            _LOGGER.debug("Coordinator shutdown started: address=%s", self.address)
            await self.client.disconnect()
            self.client = None
            _LOGGER.debug("Coordinator shutdown completed: address=%s", self.address)
        else:
            _LOGGER.debug("Coordinator shutdown: no active client: address=%s", self.address)
