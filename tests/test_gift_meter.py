import json
import re
import unittest
from pathlib import Path

from src import web_app
import gift_meter_web


class GiftMeterTest(unittest.TestCase):
    def setUp(self):
        self.config = gift_meter_web.load_config()

    def test_gifts_are_valid_and_unique(self):
        gifts = self.config["gifts"]
        names = [g["name"] for g in gifts]
        self.assertEqual(len(names), len(set(names)))
        for g in gifts:
            self.assertIsInstance(g["name"], str)
            self.assertIsInstance(g["coins"], int)
            self.assertGreater(g["coins"], 0)

    def test_formula_settings(self):
        self.assertEqual(self.config["coin_multiplier"], 3)
        for p in self.config["bonus_presets"]:
            self.assertLessEqual(p["percent"], self.config["bonus_max"])

    def test_page_is_public_and_filled_in(self):
        res = web_app.app.test_client().get("/gift-meter")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("願いのミルキーウェイ", html)
        self.assertIn('<span id="total"></span><small>目安</small>', html)
        self.assertNotRegex(html, r"__[A-Z_]+__")

    def test_homepage_version_reads_the_gift_page(self):
        html = gift_meter_web.render_page(homepage=True)
        self.assertIn('"gift_page": "gift.html"', html)
        self.assertNotIn("noindex", html)
        self.assertNotIn('"gift_page"', gift_meter_web.render_page())

    def test_analytics_only_on_homepage(self):
        home, tool = gift_meter_web.render_page(homepage=True), gift_meter_web.render_page()
        self.assertIn("G-4SPWG3XRX4", home)
        self.assertNotIn("utm_source", home)
        self.assertIn('href="/line-consult.html"', home)
        self.assertIn('href="/colorsing/"', home)
        self.assertNotIn("line-consult", tool)
        self.assertIn('id="gift-meter-tray"', home)
        self.assertNotIn('id="gift-meter-tray"', tool)
        self.assertNotIn("googletagmanager", tool)
        self.assertIn("gift.html?utm_source=gift_meter_tool&amp;", tool)

    def test_homepage_icons_exist(self):
        folder = Path("tools/gift_meter/icon")
        manifest = json.loads((folder / "gift-meter-manifest.json").read_text(encoding="utf-8"))
        used = {i["src"] for i in manifest["icons"]}
        used |= set(re.findall(r'href="(gift-meter-(?:icon|manifest)[^"]+)"', gift_meter_web.HOMEPAGE_ICONS))
        self.assertEqual(len(used), 6)
        for name in used:
            self.assertTrue((folder / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
