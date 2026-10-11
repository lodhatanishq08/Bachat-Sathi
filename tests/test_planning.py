import unittest
from app.planning import savings_plan


class PlanningTests(unittest.TestCase):
    def test_challenging_goal_never_uses_full_income_as_savings(self):
        result = savings_plan("100000", "3", "0", "20000", "", "")
        self.assertEqual(result["required_monthly_rupees"], "33333.34")
        self.assertEqual(result["status"], "requested_time_exceeds_total_resources")
        self.assertIsNone(result["estimated_months"])
        self.assertFalse(result["affordability_checked_against_expenses"])

    def test_affordable_budget_gives_conditional_twenty_month_timeline(self):
        result = savings_plan("100000", "3", "0", "20000", "15000", "5000")
        self.assertEqual(result["available_after_expenses_rupees"], "5000.00")
        self.assertEqual(result["estimated_months"], 20)
        self.assertEqual(result["status"], "extend_timeline_or_adjust_goal")
        self.assertTrue(result["affordability_checked_against_expenses"])

    def test_existing_savings_and_household_allowance_are_respected(self):
        result = savings_plan("100000", "3", "85000", "5000", "0", "5000")
        self.assertEqual(result["estimated_months"], 3)
        self.assertEqual(result["status"], "within_requested_time")
        result = savings_plan("100000", "3", "100000", "0", "0", "0")
        self.assertEqual(result["status"], "target_already_covered")

    def test_unknown_savings_are_an_explicit_assumption_not_a_fact(self):
        result = savings_plan("100000", "3", "", "20000", "", "5000")
        self.assertFalse(result["existing_savings_known"])
        self.assertIn("Illustration", result["calculation_assumption"])
        self.assertFalse(result["affordability_checked_against_expenses"])

    def test_invalid_or_unfunded_budgets_cannot_be_presented_as_affordable(self):
        result = savings_plan("100000", "3", "0", "20000", "18000", "5000")
        self.assertEqual(result["status"], "budget_exceeds_known_resources")
        self.assertIsNone(result["estimated_months"])
        result = savings_plan("100000", "3", "0", "0", "0", "0")
        self.assertEqual(result["status"], "need_positive_budget_or_other_funds")
        for target, months in (("NaN", "3"), ("0", "3"), ("100000", "0"), ("100000", "3.5")):
            with self.assertRaises(ValueError): savings_plan(target, months, "0", "20000", "15000", "5000")
