"""The design's colours read in both themes (WCAG AA), and every font the theme names ships with the app."""

import unittest
from pathlib import Path

from songhaul import theme

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class Theme(unittest.TestCase):
    def test_contrast(self):
        self.assertAlmostEqual(ratio("#FFFFFF", "#000000"), 21)
        for name, palette in theme.PALETTES.items():
            for text, background, minimum in theme.CONTRAST:
                with self.subTest(theme=name, text=text, background=background):
                    self.assertGreaterEqual(ratio(palette[text], palette[background]), minimum)

    def test_both_themes_set_the_same_roles(self):
        self.assertEqual(theme.PALETTES["dark"].keys(), theme.PALETTES["light"].keys())

    def test_fonts_ship_with_their_licence(self):
        for path in theme.FONTS.values():
            self.assertTrue((ASSETS / path).is_file(), path)
        self.assertEqual(len(list((ASSETS / "fonts").glob("OFL-*.txt"))), 2)

    def test_label_is_stable(self):
        self.assertEqual(theme.label_color("Mix"), theme.label_color("Mix"))
        self.assertIn(theme.label_color(None), theme.LABELS)


if __name__ == "__main__":
    unittest.main()
