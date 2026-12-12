"""Zengge 2014 protocol frames for Briturn bulbs (TCP :5577).

Reference: vikstrous/zengge-lightcontrol and Danielhiversen/flux_led.
Every frame ends in an 8-bit sum-of-prior-bytes checksum.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging

_COMMAND_ATTEMPTS = 2
_COMMAND_CONCURRENCY = 2
_QUERY_CONCURRENCY = 48
_RETRY_DELAY = 0.15
_CLOSE_TIMEOUT = 0.5
_LOGGER = logging.getLogger(__name__)


@dataclass
class _LoopResources:
    device_locks: dict[tuple[str, int], asyncio.Lock]
    command_slots: asyncio.Semaphore
    query_slots: asyncio.Semaphore


def _loop_resources() -> _LoopResources:
    """Return locks and limits bound to the current Home Assistant event loop."""
    loop = asyncio.get_running_loop()
    resources = getattr(loop, "_briturn_protocol_resources", None)
    if resources is None:
        resources = _LoopResources(
            device_locks={},
            command_slots=asyncio.Semaphore(_COMMAND_CONCURRENCY),
            query_slots=asyncio.Semaphore(_QUERY_CONCURRENCY),
        )
        loop._briturn_protocol_resources = resources
    return resources


def _device_lock(host: str, port: int) -> asyncio.Lock:
    """Return the per-device lock shared by commands and state queries."""
    resources = _loop_resources()
    key = (host, port)
    if key not in resources.device_locks:
        resources.device_locks[key] = asyncio.Lock()
    return resources.device_locks[key]

MASK_RGB_ONLY = 0xF0
MASK_WHITE_ONLY = 0x0F
MODE_FLAG_RGB = 0xF0
MODE_FLAG_WHITE = 0x0F
PERSIST = 0x0F


def _csum(data: bytes) -> int:
    return sum(data) & 0xFF


def _frame(*parts: int) -> bytes:
    body = bytes(parts)
    return body + bytes([_csum(body)])


def power_frame(on: bool) -> bytes:
    return _frame(0x71, 0x23 if on else 0x24, 0xF0)


def query_frame() -> bytes:
    return _frame(0x81, 0x8A, 0x8B)


def rgb_frame(r: int, g: int, b: int) -> bytes:
    r, g, b = (max(0, min(255, int(v))) for v in (r, g, b))
    return _frame(0x31, r, g, b, 0x00, 0x00, MASK_RGB_ONLY, PERSIST)


def cct_frame(ww: int, cw: int) -> bytes:
    ww = max(0, min(255, int(ww)))
    cw = max(0, min(255, int(cw)))
    return _frame(0x31, 0x00, 0x00, 0x00, ww, cw, MASK_WHITE_ONLY, PERSIST)


def brightness_frame(level_0_255: int) -> bytes:
    """Back-compat: warm-white-only brightness."""
    return cct_frame(level_0_255, 0)


@dataclass(frozen=True)
class BulbState:
    is_on: bool
    brightness: int  # 0..255, visual brightness proxy
    is_rgb_mode: bool
    rgb: tuple[int, int, int]
    ww: int
    cw: int


def parse_state(resp: bytes) -> BulbState | None:
    """Parse a 14-byte response to the 0x81/0x8A/0x8B query.

    Layout: [0]=0x81 [1]=model [2]=power(0x23/0x24) [3..5]=mode/speed
            [6]=R [7]=G [8]=B [9]=WW [10]=ver [11]=CW [12]=mode_flag [13]=csum
    """
    if len(resp) < 14 or resp[0] != 0x81:
        return None
    if resp[2] not in (0x23, 0x24) or resp[13] != _csum(resp[:13]):
        return None
    if resp[12] not in (MODE_FLAG_RGB, MODE_FLAG_WHITE):
        return None
    is_on = resp[2] == 0x23
    r, g, b = resp[6], resp[7], resp[8]
    ww, cw = resp[9], resp[11]
    is_rgb_mode = resp[12] == MODE_FLAG_RGB
    if is_rgb_mode:
        brightness = max(r, g, b)
    else:
        # WW and CW together make the requested white brightness. Taking only
        # the stronger channel incorrectly halves brightness near the middle
        # of the color-temperature range.
        brightness = min(255, ww + cw)
    return BulbState(
        is_on=is_on,
        brightness=brightness,
        is_rgb_mode=is_rgb_mode,
        rgb=(r, g, b),
        ww=ww,
        cw=cw,
    )


async def _rw_unlocked(
    host: str,
    port: int,
    payload: bytes,
    read_bytes: int,
    timeout: float,
    retries: int = _COMMAND_ATTEMPTS - 1,
) -> bytes:
    """Send one frame with bounded retries; caller must hold both locks."""
    attempts = max(1, int(retries) + 1)
    for attempt in range(attempts):
        writer: asyncio.StreamWriter | None = None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=timeout
            )
            writer.write(payload)
            await asyncio.wait_for(writer.drain(), timeout=timeout)
            if read_bytes <= 0:
                return b""
            return await asyncio.wait_for(reader.readexactly(read_bytes), timeout=timeout)
        except asyncio.IncompleteReadError as err:
            if attempt + 1 == attempts:
                return err.partial
            _LOGGER.debug(
                "Briturn %s returned a partial response; retrying (%s/%s)",
                host,
                attempt + 1,
                attempts,
            )
        except (OSError, TimeoutError):
            if attempt + 1 == attempts:
                raise
            _LOGGER.debug(
                "Briturn %s command timed out or disconnected; retrying (%s/%s)",
                host,
                attempt + 1,
                attempts,
            )
        finally:
            if writer is not None:
                writer.close()
                try:
                    await asyncio.wait_for(writer.wait_closed(), timeout=_CLOSE_TIMEOUT)
                except Exception:  # noqa: BLE001
                    pass

        await asyncio.sleep(_RETRY_DELAY * (attempt + 1))
    return b""


async def _rw(
    host: str,
    port: int,
    payload: bytes,
    read_bytes: int,
    timeout: float,
    retries: int = _COMMAND_ATTEMPTS - 1,
) -> bytes:
    """Serialize a single frame with every other operation on this bulb."""
    resources = _loop_resources()
    async with _device_lock(host, port):
        slots = resources.query_slots if read_bytes else resources.command_slots
        async with slots:
            return await _rw_unlocked(host, port, payload, read_bytes, timeout, retries)


async def _send_color_and_power(
    host: str, color_payload: bytes, port: int, timeout: float
) -> None:
    """Keep the color + power sequence atomic relative to polling and other calls."""
    resources = _loop_resources()
    async with _device_lock(host, port):
        async with resources.command_slots:
            await _rw_unlocked(host, port, color_payload, 0, timeout)
            await _rw_unlocked(host, port, power_frame(True), 0, timeout)


async def async_send_power(host: str, on: bool, port: int = 5577, timeout: float = 3.0) -> None:
    await _rw(host, port, power_frame(on), 0, timeout)


async def async_send_rgb(host: str, r: int, g: int, b: int, port: int = 5577, timeout: float = 3.0) -> None:
    await _rw(host, port, rgb_frame(r, g, b), 0, timeout)


async def async_send_cct(host: str, ww: int, cw: int, port: int = 5577, timeout: float = 3.0) -> None:
    await _rw(host, port, cct_frame(ww, cw), 0, timeout)


async def async_send_rgb_and_power(
    host: str, r: int, g: int, b: int, port: int = 5577, timeout: float = 3.0
) -> None:
    """Set RGB and power without allowing a state poll between the frames."""
    await _send_color_and_power(host, rgb_frame(r, g, b), port, timeout)


async def async_send_cct_and_power(
    host: str, ww: int, cw: int, port: int = 5577, timeout: float = 3.0
) -> None:
    """Set color temperature and power without an interleaved state poll."""
    await _send_color_and_power(host, cct_frame(ww, cw), port, timeout)


async def async_send_brightness(host: str, level: int, port: int = 5577, timeout: float = 3.0) -> None:
    await _rw(host, port, brightness_frame(level), 0, timeout)


async def async_query_state(
    host: str,
    port: int = 5577,
    timeout: float = 3.0,
    retries: int = _COMMAND_ATTEMPTS - 1,
) -> BulbState | None:
    resp = await _rw(host, port, query_frame(), 14, timeout, retries)
    return parse_state(resp)
