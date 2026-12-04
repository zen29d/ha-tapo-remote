"""Tapo Remote: Tapo hub sensors read from TP-Link's cloud (for hubs HA can't reach locally)."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_SCAN_MINUTES, CONF_SENSORS, DEFAULT_SCAN_MINUTES
from .coordinator import TapoRemoteCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = TapoRemoteCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def _options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    # data updates (token cache) also call this; reload only when the sensor choice changed
    coordinator: TapoRemoteCoordinator = entry.runtime_data
    if (set(entry.options.get(CONF_SENSORS, entry.data.get(CONF_SENSORS, []))) != coordinator.selected
            or entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES) != coordinator.scan_minutes):
        await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(hass: HomeAssistant, entry: ConfigEntry, device) -> bool:
    """Allow deleting a device (e.g. a sensor no longer chosen) from the UI."""
    return True
