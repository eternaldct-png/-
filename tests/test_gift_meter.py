import unittest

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
        self.assertNotRegex(html, r"__[A-Z_]+__")


if __name__ == "__main__":
    unittest.main()
