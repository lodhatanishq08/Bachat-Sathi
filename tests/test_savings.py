from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.savings import SavingsStore, money_to_paise, today


class SavingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite3"
        self.store = SavingsStore(self.path)
        self.deadline = (today() + timedelta(days=28)).isoformat()

    def goal(self, target="6000"):
        return self.store.create_goal("School fees", target, self.deadline)

    def test_money_is_exact(self):
        self.assertEqual(money_to_paise("20.10"), 2010)
        for value in ["NaN", "Infinity", "0", "-5", "12.001", "hello", "10000001"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                money_to_paise(value)

    def test_create_save_and_reopen(self):
        self.goal()
        self.store.add_savings("20", "first")
        self.store.add_savings("50", "second")
        state = SavingsStore(self.path).snapshot()
        self.assertEqual(state["saved_paise"], 7000)
        self.assertEqual(state["remaining_paise"], 593000)
        self.assertEqual(state["suggested_weekly_paise"], 148250)
        self.assertEqual(len(state["entries"]), 2)

    def test_retry_does_not_duplicate(self):
        self.goal()
        self.store.add_savings("50", "same-request")
        state = self.store.add_savings("50", "same-request")
        self.assertEqual(state["saved_paise"], 5000)
        self.assertEqual(len(state["entries"]), 1)
        with self.assertRaises(ValueError):
            self.store.add_savings("100", "same-request")

    def test_concurrent_requests_preserve_total(self):
        self.goal()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda n: self.store.add_savings("10", str(n)), range(12)))
        self.assertEqual(self.store.snapshot()["saved_paise"], 12000)

    def test_savings_need_goal(self):
        with self.assertRaises(ValueError):
            self.store.add_savings("50", "first")

    def test_goal_cannot_be_overwritten(self):
        self.goal()
        with self.assertRaises(ValueError):
            self.store.create_goal("Another goal", "1000", self.deadline)
        self.assertEqual(self.store.snapshot()["goal"]["name"], "School fees")

    def test_invalid_goal(self):
        for name, deadline in [("   ", self.deadline), ("School", today().isoformat()), ("School", "invalid")]:
            with self.subTest(name=name, deadline=deadline), self.assertRaises(ValueError):
                self.store.create_goal(name, "6000", deadline)

    def test_over_target_does_not_make_negative_plan(self):
        self.goal("50")
        state = self.store.add_savings("70", "first")
        self.assertEqual(state["remaining_paise"], 0)
        self.assertEqual(state["suggested_weekly_paise"], 0)
        self.assertEqual(state["progress_percent"], 140)


if __name__ == "__main__":
    unittest.main()
