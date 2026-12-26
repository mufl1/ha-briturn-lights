"""Briturn light entity: on/off, brightness, RGB, and color temperature."""
from __future__ import annotations

from datetime import timedelta
import logging
from time import monotonic
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .bulbs import bulb_address, bulb_keys, bulb_mac, read_mac, with_mac
from .color import (
    MAX_KELVIN,
    MIN_KELVIN,
    kelvin_to_ww_cw as _kelvin_to_ww_cw,
    scale_rgb as _scale_rgb,
    unscale_rgb as _unscale_rgb,
    ww_cw_to_kelvin as _ww_cw_to_kelvin,
)
from .const import CONF_HOSTS, DOMAIN
from .protocol import (
    async_query_state,
    async_send_cct_and_power,
    async_send_power,
    async_send_rgb_and_power,
)

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=30)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    data = entry.data
    base_name = data.get(CONF_NAME) or "Briturn"
    if hosts := data.get(CONF_HOSTS):
        entities = [
            BriturnLight(
                entry,
                host,
                f"{base_name} {host.rsplit('.', 1)[-1]}",
                multi_bulb_entry=True,
            )
            for host in hosts
        ]
    else:
        # Preserve entity IDs and device registry identity for existing entries.
        entities = [BriturnLight(entry, bulb_keys(data)[0], base_name)]
    async_add_entities(entities, update_before_add=True)


class BriturnLight(LightEntity):
    _attr_supported_color_modes = {ColorMode.RGB, ColorMode.COLOR_TEMP}
    _attr_min_color_temp_kelvin = MIN_KELVIN
    _attr_max_color_temp_kelvin = MAX_KELVIN
    _attr_has_entity_name = False
    _attr_should_poll = True

    def __init__(
        self, entry: ConfigEntry, host: str, name: str, *, multi_bulb_entry: bool = False
    ) -> None:
        entry_id = entry.entry_id
        self._entry = entry
        # The configured IP is the bulb's stable key, not necessarily its address.
        self._key = host
        self._attr_unique_id = (
            f"briturn_{entry_id}_{host}" if multi_bulb_entry else f"briturn_{entry_id}"
        )
        self._attr_name = name
        self._attr_is_on = False
        self._attr_brightness = 255
        self._attr_color_mode = ColorMode.COLOR_TEMP
        self._attr_rgb_color = (255, 255, 255)
        self._attr_color_temp_kelvin = (MIN_KELVIN + MAX_KELVIN) // 2
        self._attr_available = False
        self._optimistic_state_until = 0.0
        self._target_brightness: int | None = None
        self._unscaled_rgb: tuple[int, int, int] = (255, 255, 255)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, host if multi_bulb_entry else entry_id)},
            name=name,
            manufacturer="Briturn",
            model="Zengge 2014 Wi-Fi Bulb",
        )

    @property
    def _host(self) -> str:
        """Return the current address, which DHCP discovery may have updated."""
        return bulb_address(self._entry.data, self._key)

    async def _async_check_mac(self, host: str) -> bool:
        """Learn this bulb's MAC; return False if another known bulb answered."""
        mac = await self.hass.async_add_executor_job(read_mac, host)
        if mac is None or host != self._host:
            return True
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            for key in bulb_keys(entry.data):
                if (entry.entry_id, key) == (self._entry.entry_id, self._key):
                    continue
                if bulb_mac(entry.data, key) == mac:
                    return False

        # The device does not exist yet during the first update.
        if (
            self.device_entry is None
            or bulb_mac(self._entry.data, self._key) is not None
            or self._key not in bulb_keys(self._entry.data)
        ):
            return True
        self.hass.config_entries.async_update_entry(
            self._entry, data=with_mac(self._entry.data, self._key, mac)
        )
        try:
            # Lets Home Assistant's DHCP discovery recognize this bulb by MAC.
            dr.async_get(self.hass).async_get_or_create(
                config_entry_id=self._entry.entry_id,
                identifiers=self._attr_device_info["identifiers"],
                connections={(dr.CONNECTION_NETWORK_MAC, mac)},
            )
        except HomeAssistantError as err:
            # Another integration, such as a router, may own this MAC. The
            # manifest's vendor prefix still matches the bulb in that case.
            _LOGGER.debug("briturn %s MAC not linked to device: %s", host, err)
        return True

    async def async_turn_on(self, **kwargs: Any) -> None:
        brightness = int(
            kwargs.get(
                ATTR_BRIGHTNESS,
                self._target_brightness or self._attr_brightness or 255,
            )
        )
        rgb = kwargs.get(ATTR_RGB_COLOR)
        kelvin = kwargs.get(ATTR_COLOR_TEMP_KELVIN)

        try:
            if rgb is not None:
                self._unscaled_rgb = tuple(int(c) for c in rgb)  # type: ignore[assignment]
                self._attr_rgb_color = self._unscaled_rgb
                self._attr_color_mode = ColorMode.RGB
                await async_send_rgb_and_power(
                    self._host, *_scale_rgb(self._unscaled_rgb, brightness)
                )
            elif kelvin is not None:
                self._attr_color_temp_kelvin = int(kelvin)
                self._attr_color_mode = ColorMode.COLOR_TEMP
                ww, cw = _kelvin_to_ww_cw(self._attr_color_temp_kelvin, brightness)
                await async_send_cct_and_power(self._host, ww, cw)
            else:
                # No color specified — re-issue current color at the new brightness.
                if self._attr_color_mode == ColorMode.RGB:
                    await async_send_rgb_and_power(
                        self._host, *_scale_rgb(self._unscaled_rgb, brightness)
                    )
                else:
                    ww, cw = _kelvin_to_ww_cw(
                        self._attr_color_temp_kelvin or (MIN_KELVIN + MAX_KELVIN) // 2,
                        brightness,
                    )
                    await async_send_cct_and_power(self._host, ww, cw)

            self._attr_brightness = brightness
            self._target_brightness = brightness
            self._attr_is_on = True
            self._attr_available = True
            self._optimistic_state_until = monotonic() + 1.0
        except (OSError, TimeoutError) as err:
            _LOGGER.warning(
                "briturn %s turn_on failed after protocol retries (%s): %s",
                self._host,
                type(err).__name__,
                err,
            )
            self._attr_available = False
            raise HomeAssistantError(
                f"Unable to send the command to Briturn bulb {self._host}"
            ) from err

    async def async_turn_off(self, **kwargs: Any) -> None:
        try:
            await async_send_power(self._host, False)
            if self._target_brightness is None:
                self._target_brightness = self._attr_brightness or 255
            self._attr_is_on = False
            self._attr_available = True
            self._optimistic_state_until = monotonic() + 1.0
        except (OSError, TimeoutError) as err:
            _LOGGER.warning(
                "briturn %s turn_off failed after protocol retries (%s): %s",
                self._host,
                type(err).__name__,
                err,
            )
            self._attr_available = False
            raise HomeAssistantError(
                f"Unable to send the command to Briturn bulb {self._host}"
            ) from err

    async def async_update(self) -> None:
        # HA refreshes polled entities immediately after a service call. Briturn
        # does not acknowledge write frames, so an immediate query can return
        # the previous state and overwrite the state we just commanded.
        if monotonic() < self._optimistic_state_until:
            return

        try:
            host = self._host
            state = await async_query_state(host)
        except (OSError, TimeoutError) as err:
            _LOGGER.debug("briturn %s poll failed: %s", self._host, err)
            self._attr_available = False
            return

        if state is None or not await self._async_check_mac(host):
            self._attr_available = False
            return
        if monotonic() < self._optimistic_state_until:
            # A command finished during the MAC lookup; this reply is older.
            return

        self._attr_available = True
        self._attr_is_on = state.is_on
        if self._target_brightness is None:
            self._target_brightness = state.brightness or (255 if state.is_on else 0)
        elif abs(state.brightness - self._target_brightness) > max(
            5, round(self._target_brightness * 0.03)
        ):
            # Device replies can quantize a just-commanded value slightly low.
            # Keep that rounding from compounding on later color changes, but
            # still accept a meaningful brightness change made in the vendor app.
            self._target_brightness = state.brightness
        self._attr_brightness = self._target_brightness
        if state.is_rgb_mode:
            self._attr_color_mode = ColorMode.RGB
            if state.brightness > 0:
                self._unscaled_rgb = _unscale_rgb(state.rgb, state.brightness)
            self._attr_rgb_color = self._unscaled_rgb
        else:
            self._attr_color_mode = ColorMode.COLOR_TEMP
            self._attr_color_temp_kelvin = _ww_cw_to_kelvin(state.ww, state.cw)
