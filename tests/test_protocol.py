from __future__ import annotations

import asyncio
import unittest

from tests.module_loader import load_component_module

protocol = load_component_module("briturn_test_protocol", "protocol.py")


def state_frame(
    *,
    is_on: bool = True,
    rgb: tuple[int, int, int] = (0, 0, 0),
    ww: int = 0,
    cw: int = 0,
    mode: int = protocol.MODE_FLAG_WHITE,
) -> bytes:
    body = bytes(
        (
            0x81,
            0x35,
            0x23 if is_on else 0x24,
            0,
            0,
            0,
            rgb[0],
            rgb[1],
            rgb[2],
            ww,
            0,
            cw,
            mode,
        )
    )
    return body + bytes((sum(body) & 0xFF,))


class ProtocolFrameTests(unittest.TestCase):
    def test_command_frames_and_checksums(self) -> None:
        self.assertEqual(protocol.power_frame(True), bytes.fromhex("71 23 f0 84"))
        self.assertEqual(protocol.power_frame(False), bytes.fromhex("71 24 f0 85"))
        self.assertEqual(protocol.query_frame(), bytes.fromhex("81 8a 8b 96"))
        self.assertEqual(
            protocol.rgb_frame(1, 2, 3), bytes.fromhex("31 01 02 03 00 00 f0 0f 36")
        )
        self.assertEqual(
            protocol.cct_frame(120, 80), bytes.fromhex("31 00 00 00 78 50 0f 0f 17")
        )
        self.assertEqual(protocol.rgb_frame(-10, 300, 17)[1:4], bytes((0, 255, 17)))

    def test_parse_rgb_and_dual_white_brightness(self) -> None:
        rgb = protocol.parse_state(
            state_frame(rgb=(60, 127, 200), mode=protocol.MODE_FLAG_RGB)
        )
        white = protocol.parse_state(state_frame(ww=120, cw=120))
        self.assertIsNotNone(rgb)
        self.assertEqual(rgb.brightness, 200)
        self.assertTrue(rgb.is_rgb_mode)
        self.assertIsNotNone(white)
        self.assertEqual(white.brightness, 240)
        self.assertFalse(white.is_rgb_mode)

    def test_parse_state_rejects_bad_headers_status_checksum_mode_and_length(self) -> None:
        valid = state_frame(ww=100)
        self.assertIsNone(protocol.parse_state(valid[:-1]))
        self.assertIsNone(protocol.parse_state(mutate_state_field(valid, 0, 0x80)))
        self.assertIsNone(protocol.parse_state(mutate_state_field(valid, 2, 0x22)))
        self.assertIsNone(protocol.parse_state(mutate_state_field(valid, 12, 0x55)))
        self.assertIsNone(protocol.parse_state(valid[:-1] + bytes((valid[13] ^ 0x01,))))


def mutate_state_field(frame: bytes, index: int, value: int) -> bytes:
    body = bytearray(frame[:-1])
    body[index] = value
    return bytes(body) + bytes((sum(body) & 0xFF,))


class ProtocolNetworkTests(unittest.IsolatedAsyncioTestCase):
    async def _server(self, handler):
        server = await asyncio.start_server(handler, "0.0.0.0", 0)

        async def close_server() -> None:
            server.close()
            await server.wait_closed()

        self.addAsyncCleanup(close_server)
        return server, server.sockets[0].getsockname()[1]

    async def test_query_sends_exact_frame_and_parses_reply(self) -> None:
        requests: list[bytes] = []

        async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            requests.append(await reader.readexactly(4))
            writer.write(state_frame(ww=110, cw=90))
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        _, port = await self._server(handler)
        state = await protocol.async_query_state("127.0.0.1", port, timeout=0.5)
        self.assertEqual(requests, [protocol.query_frame()])
        self.assertIsNotNone(state)
        self.assertEqual(state.brightness, 200)

    async def test_query_retries_one_partial_response(self) -> None:
        requests: list[bytes] = []

        async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            requests.append(await reader.readexactly(4))
            if len(requests) == 1:
                writer.close()
                await writer.wait_closed()
                return
            writer.write(state_frame(ww=180))
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        _, port = await self._server(handler)
        state = await protocol.async_query_state(
            "127.0.0.1", port, timeout=0.5, retries=1
        )
        self.assertEqual(len(requests), 2)
        self.assertIsNotNone(state)
        self.assertEqual(state.brightness, 180)

    async def test_discovery_probe_can_disable_nested_retry(self) -> None:
        requests = 0

        async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            nonlocal requests
            requests += 1
            await reader.readexactly(4)
            writer.close()
            await writer.wait_closed()

        _, port = await self._server(handler)
        state = await protocol.async_query_state(
            "127.0.0.1", port, timeout=0.5, retries=0
        )
        self.assertIsNone(state)
        self.assertEqual(requests, 1)

    async def test_cct_and_power_are_separate_ordered_tcp_frames(self) -> None:
        frames: list[bytes] = []
        frames_received = asyncio.Event()

        async def handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            frames.append(await reader.read())
            if len(frames) == 2:
                frames_received.set()
            writer.close()
            await writer.wait_closed()

        _, port = await self._server(handler)
        await protocol.async_send_cct_and_power("127.0.0.1", 120, 80, port, 0.5)
        await asyncio.wait_for(frames_received.wait(), timeout=1.0)
        self.assertEqual(
            frames,
            [protocol.cct_frame(120, 80), protocol.power_frame(True)],
        )

    async def test_writes_are_limited_but_queries_remain_parallel(self) -> None:
        active = {"command": 0, "query": 0}
        max_active = {"command": 0, "query": 0}
        original = protocol._rw_unlocked

        async def delayed_frame(host, port, payload, read_bytes, timeout, retries=1):
            kind = "query" if read_bytes else "command"
            active[kind] += 1
            max_active[kind] = max(max_active[kind], active[kind])
            await asyncio.sleep(0.02)
            active[kind] -= 1
            return state_frame(ww=100) if read_bytes else b""

        protocol._rw_unlocked = delayed_frame
        try:
            await asyncio.gather(
                *(
                    protocol._rw(f"device-{index}", 5577, b"cmd", 0, 0.5)
                    for index in range(6)
                )
            )
            await asyncio.gather(
                *(
                    protocol._rw(f"device-{index}", 5577, b"query", 14, 0.5)
                    for index in range(6)
                )
            )
        finally:
            protocol._rw_unlocked = original

        self.assertEqual(max_active["command"], 2)
        self.assertEqual(max_active["query"], 6)


if __name__ == "__main__":
    unittest.main()
