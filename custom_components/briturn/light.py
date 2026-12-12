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
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_HOSTS, DOMAIN
from .protocol import (
    async_query_state,
    async_send_cct_and_power,
    async_send_power,
    async_send_rgb_and_power,
)

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=30)

MIN_KELVIN = 2700
MAX_KELVIN = 6500


def _kelvin_to_ww_cw(kelvin: int, brightness: int) -> tuple[int, int]:
    k = max(MIN_KELVIN, min(MAX_KELVIN, int(kelvin)))
    cool_ratio = (k - MIN_KELVIN) / (MAX_KELVIN - MIN_KELVIN)
    warm_ratio = 1 - cool_ratio
    b = max(0, min(255, int(brightness)))
    return int(round(b * warm_ratio)), int(round(b * cool_ratio))


def _ww_cw_to_kelvin(ww: int, cw: int) -> int:
    total = ww + cw
    if total <= 0:
        return (MIN_KELVIN + MAX_KELVIN) // 2
    cool_ratio = cw / total
    return int(round(MIN_KELVIN + cool_ratio * (MAX_KELVIN - MIN_KELVIN)))


def _scale_rgb(rgb: tuple[int, int, int], brightness: int) -> tuple[int, int, int]:
    b = max(0, min(255, int(brightness))) / 255.0
    return tuple(int(round(max(0, min(255, c)) * b)) for c in rgb)  # type: ignore[return-value]


def _unscale_rgb(rgb: tuple[int, int, int], brightness: int) -> tuple[int, int, int]:
    """Recover the unscaled color from the RGB values returned by the bulb."""
    if brightness <= 0:
        return (0, 0, 0)
    return tuple(
        max(0, min(255, int(round(channel * 255 / brightness))))
        for channel in rgb
    )  # type: ignore[return-value]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    data = hass.data[DOMAIN][entry.entry_id]
    base_name = data.get(CONF_NAME) or "Briturn"
    if hosts := data.get(CONF_HOSTS):
        entities = [
            BriturnLight(
                entry.entry_id,
                host,
                f"{base_name} {host.rsplit('.', 1)[-1]}",
                multi_bulb_entry=True,
            )
            for host in hosts
        ]
    else:
        # Preserve entity IDs and device registry identity for existing entries.
        entities = [BriturnLight(entry.entry_id, data[CONF_HOST], base_name)]
    async_add_entities(entities, update_before_add=True)


class BriturnLight(LightEntity):
    _attr_supported_color_modes = {ColorMode.RGB, ColorMode.COLOR_TEMP}
    _attr_min_color_temp_kelvin = MIN_KELVIN
    _attr_max_color_temp_kelvin = MAX_KELVIN
    _attr_has_entity_name = False
    _attr_should_poll = True

    def __init__(
        self, entry_id: str, host: str, name: str, *, multi_bulb_entry: bool = False
    ) -> None:
        self._host = host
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
            state = await async_query_state(self._host)
        except (OSError, TimeoutError) as err:
            _LOGGER.debug("briturn %s poll failed: %s", self._host, err)
            self._attr_available = False
            return

        if state is None:
            self._attr_available = False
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
