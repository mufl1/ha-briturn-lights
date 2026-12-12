"""Pure color and brightness conversions for Briturn's dual-white bulbs."""
from __future__ import annotations

MIN_KELVIN = 2700
MAX_KELVIN = 6500


def kelvin_to_ww_cw(kelvin: int, brightness: int) -> tuple[int, int]:
    """Convert color temperature and brightness to warm/cool channel levels."""
    kelvin = max(MIN_KELVIN, min(MAX_KELVIN, int(kelvin)))
    cool_ratio = (kelvin - MIN_KELVIN) / (MAX_KELVIN - MIN_KELVIN)
    brightness = max(0, min(255, int(brightness)))
    warm = int(round(brightness * (1 - cool_ratio)))
    # Derive the second channel from the first so rounding never changes the
    # combined white brightness by one level.
    cool = brightness - warm
    return warm, cool


def ww_cw_to_kelvin(ww: int, cw: int) -> int:
    """Convert warm/cool channel levels to an approximate color temperature."""
    total = ww + cw
    if total <= 0:
        return (MIN_KELVIN + MAX_KELVIN) // 2
    cool_ratio = cw / total
    return int(round(MIN_KELVIN + cool_ratio * (MAX_KELVIN - MIN_KELVIN)))


def scale_rgb(rgb: tuple[int, int, int], brightness: int) -> tuple[int, int, int]:
    """Scale an RGB color by Home Assistant's 0..255 brightness value."""
    factor = max(0, min(255, int(brightness))) / 255.0
    return tuple(
        int(round(max(0, min(255, int(channel))) * factor)) for channel in rgb
    )  # type: ignore[return-value]


def unscale_rgb(rgb: tuple[int, int, int], brightness: int) -> tuple[int, int, int]:
    """Recover the unscaled RGB color reported after brightness scaling."""
    if brightness <= 0:
        return (0, 0, 0)
    return tuple(
        max(0, min(255, int(round(channel * 255 / brightness))))
        for channel in rgb
    )  # type: ignore[return-value]
