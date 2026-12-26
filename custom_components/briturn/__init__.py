"""Briturn Zengge-2014 Wi-Fi bulb integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .bulbs import without_bulb
from .const import CONF_HOSTS, DOMAIN

PLATFORMS: list[Platform] = [Platform.LIGHT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Let one bulb be deleted from an entry that holds several."""
    hosts = entry.data.get(CONF_HOSTS, [])
    key = next(
        (
            identifier[1]
            for identifier in device_entry.identifiers
            if identifier[0] == DOMAIN and identifier[1] in hosts
        ),
        None,
    )
    if key is None or len(hosts) == 1:
        # The last bulb goes away with its config entry.
        return False
    hass.config_entries.async_update_entry(entry, data=without_bulb(entry.data, key))
    return True
