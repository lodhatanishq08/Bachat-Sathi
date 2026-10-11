"""Budget illustrations calculated in integer paise, without promised returns."""
from decimal import Decimal, InvalidOperation


def nonnegative_money(value):
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Use a rupee amount, for example 20000.00.") from None
    if not number.is_finite() or not 0 <= number <= 10_000_000 or number * 100 != (number * 100).to_integral_value():
        raise ValueError("Use a nonnegative rupee amount with at most two decimal places.")
    return int(number * 100)


def amount(paise):
    return f"{paise // 100}.{paise % 100:02d}"


def savings_plan(target, months, already_saved, monthly_resources, monthly_expenses, monthly_budget):
    target = nonnegative_money(target)
    if not target: raise ValueError("The savings target must be positive.")
    if not isinstance(months, str) or not months.isascii() or not months.isdigit() or not 1 <= int(months) <= 600:
        raise ValueError("Use a whole-number timeframe from 1 to 600 months.")
    months = int(months)
    values = [nonnegative_money(value) if value != "" else None
              for value in (already_saved, monthly_resources, monthly_expenses, monthly_budget)]
    saved, resources, expenses, budget = values
    remaining = max(0, target - (saved or 0))
    required = (remaining + months - 1) // months
    available = max(0, resources - expenses) if resources is not None and expenses is not None else None
    result = {
        "target_rupees": amount(target), "requested_months": months,
        "existing_savings_known": saved is not None,
        "calculation_assumption": "User supplied existing savings." if saved is not None else "Illustration assumes zero existing savings; ask before treating this as their actual plan.",
        "remaining_rupees": amount(remaining), "required_monthly_rupees": amount(required),
        "available_after_expenses_rupees": amount(available) if available is not None else None,
        "monthly_budget_rupees": amount(budget) if budget is not None else None,
        "affordability_checked_against_expenses": available is not None and budget is not None and budget <= available,
        "estimated_months": None, "status": "need_affordable_monthly_budget",
        "conditions": "No interest or investment returns assumed. Timeline depends on consistently setting aside this budget without sacrificing essentials.",
    }
    if not remaining:
        result.update(status="target_already_covered", estimated_months=0)
    elif budget is not None and budget > 0:
        # An unverified budget cannot support a claim that this is an affordable plan.
        ceiling = available if available is not None else resources
        if ceiling is not None and budget > ceiling:
            result["status"] = "budget_exceeds_known_resources"
        else:
            estimate = (remaining + budget - 1) // budget
            result.update(status="within_requested_time" if estimate <= months else "extend_timeline_or_adjust_goal",
                          estimated_months=estimate)
    elif budget == 0:
        result["status"] = "need_positive_budget_or_other_funds"
    elif available is not None and required > available:
        result["status"] = "requested_time_exceeds_available_budget"
    elif resources is not None and required > resources:
        result["status"] = "requested_time_exceeds_total_resources"
    return result
