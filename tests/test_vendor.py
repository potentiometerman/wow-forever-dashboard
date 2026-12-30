import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collector"))
import vendor


class Vendor(unittest.TestCase):
    def test_from_tooltip(self):
        tip = {"lines": [{"t": "Crafting Reagent", "c": "b"}, {"k": "money", "t": "Sell Price:", "m": 13}]}
        self.assertEqual(vendor.from_tooltip(tip), 13)
        self.assertEqual(vendor.from_tooltip({"lines": [{"t": "Quest Item"}]}), 0)  # no sell price
        self.assertIsNone(vendor.from_tooltip({"error": "x"}))

    def test_todo_and_fill(self):
        latest = {"1": [[5, 5, 5, 10, 1], None], "2": [[5, 5, 5, 500, 9], [5, 5, 5, 5, 1]], "3": [None, [1, 1, 1, 50, 2]], "4:9": [[1, 1, 1, 999, 1]]}
        prices = {"3": 7}
        self.assertEqual(vendor.todo(prices, latest, 5), [2, 1])
        tips = {2: {"lines": [{"k": "money", "m": 40}]}, 1: {"lines": []}}
        waits = []
        self.assertEqual(vendor.fill(prices, [2, 1], tips.get, waits.append, 0.4), 2)
        self.assertEqual(prices, {"3": 7, "2": 40, "1": 0})
        self.assertEqual(waits, [0.4])

    def test_near_keeps_levels_up_to_a_quarter_over(self):
        hist = {0: {"5": {"113": {"l": [[80, 3, 1], [100, 2, 1], [125, 4, 2], [126, 9, 1]]}, "110": {"l": [[200, 1, 1]]}},
                    "6": {"113": {"l": [[1, 5, 1]]}}, "7": {"113": {"l": [[1, 5, 1]]}}, "8": {"113": {}}}}
        vhist = {0: {"5:12": {"110": {"l": [[90, 1, 1]]}}}}
        out = vendor.near({"5": 100, "6": 0, "8": 50}, [hist, vhist], [113, 110])   # 6: no sell price, 7: unknown
        self.assertEqual(out, {"113": {"5": [[80, 3], [100, 2], [125, 4]]}, "110": {"5:12": [[90, 1]]}})

    def test_avg7_weights_days_and_drops_old_points(self):
        hour = 100 * 24 + 5
        e = {"h": [[hour, 1, 200, 5, 1], [hour - 1, 1, 100, 5, 1], [hour - 168, 1, 9999, 5, 1]],
             "d": [[99, 1, 50, 5, 24], [92, 1, 9999, 5, 24]]}
        self.assertEqual(vendor.avg7(e, hour), round((200 + 100 + 50 * 24) / 26))
        self.assertIsNone(vendor.avg7({}, hour))
        near = {"113": {"5": [[80, 3]]}, "110": {}}
        self.assertEqual(vendor.near_avg(near, [{0: {"5": {"113": e, "110": e}, "6": {"113": e}}}], hour),
                         {"113": {"5": 58}, "110": {}})

    def test_avg7_skips_joke_prices(self):
        days = lambda *m: {"d": [[100 - i, 1, x, 5, 24] for i, x in enumerate(m)]}
        self.assertEqual(vendor.avg7(days(24, 25, 30, 31, 250000487), 2405), round((24 + 25 + 30 + 31) / 4))
        self.assertEqual(vendor.avg7(days(100, 100, 100, 400), 2405), 175)  # a real jump still counts

    def test_seed_loads_and_live_wins(self):
        p = vendor.with_seed({"2589": 99})
        self.assertEqual(p["2589"], 99)
        self.assertGreater(len(p), 1000)
        self.assertEqual(vendor.with_seed({"273131": 25000})["273131"], 5000)  # a known wrong price is corrected


if __name__ == "__main__":
    unittest.main()
