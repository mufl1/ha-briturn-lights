from __future__ import annotations

import unittest

from tests.module_loader import load_component_module

color = load_component_module("briturn_test_color", "color.py")


class ColorConversionTests(unittest.TestCase):
    def test_kelvin_endpoints_map_to_expected_channels(self) -> None:
        self.assertEqual(color.kelvin_to_ww_cw(2700, 255), (255, 0))
        self.assertEqual(color.kelvin_to_ww_cw(6500, 255), (0, 255))

    def test_kelvin_and_brightness_inputs_are_clamped(self) -> None:
        self.assertEqual(color.kelvin_to_ww_cw(1000, 255), (255, 0))
        self.assertEqual(color.kelvin_to_ww_cw(9000, 255), (0, 255))
        self.assertEqual(color.kelvin_to_ww_cw(2700, -5), (0, 0))
        self.assertEqual(color.kelvin_to_ww_cw(2700, 300), (255, 0))

    def test_white_channel_sum_preserves_every_brightness_level(self) -> None:
        for kelvin in range(color.MIN_KELVIN, color.MAX_KELVIN + 1, 37):
            for brightness in range(256):
                with self.subTest(kelvin=kelvin, brightness=brightness):
                    ww, cw = color.kelvin_to_ww_cw(kelvin, brightness)
                    self.assertGreaterEqual(ww, 0)
                    self.assertLessEqual(ww, 255)
                    self.assertGreaterEqual(cw, 0)
                    self.assertLessEqual(cw, 255)
                    self.assertEqual(ww + cw, brightness)

    def test_white_channel_readback_recovers_color_temperature(self) -> None:
        for kelvin in (2700, 3000, 4000, 4600, 5500, 6500):
            ww, cw = color.kelvin_to_ww_cw(kelvin, 200)
            recovered = color.ww_cw_to_kelvin(ww, cw)
            with self.subTest(kelvin=kelvin):
                # Integer WW/CW channels quantize the color-temperature readback.
                self.assertLessEqual(abs(recovered - kelvin), 25)

    def test_zero_white_channels_use_neutral_temperature(self) -> None:
        self.assertEqual(
            color.ww_cw_to_kelvin(0, 0),
            (color.MIN_KELVIN + color.MAX_KELVIN) // 2,
        )

    def test_rgb_scale_and_unscale(self) -> None:
        self.assertEqual(color.scale_rgb((255, 128, 16), 255), (255, 128, 16))
        self.assertEqual(color.scale_rgb((255, 0, 0), 128), (128, 0, 0))
        self.assertEqual(color.unscale_rgb((128, 0, 0), 128), (255, 0, 0))
        self.assertEqual(color.scale_rgb((-5, 128, 300), 255), (0, 128, 255))
        self.assertEqual(color.unscale_rgb((0, 0, 0), 0), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
