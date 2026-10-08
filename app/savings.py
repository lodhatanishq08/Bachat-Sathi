"""Local demo savings ledger. All money is stored as integer paise."""

from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sqlite3

IST = timezone(timedelta(hours=5, minutes=30))


def today():
    return datetime.now(IST).date()


def money_to_paise(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Enter a valid amount.") from None
    if not amount.is_finite() or not Decimal("1") <= amount <= Decimal("10000000"):
        raise ValueError("Enter an amount from ₹1 to ₹1,00,00,000.")
    if amount * 100 != (amount * 100).to_integral_value():
        raise ValueError("Amounts can have at most two decimal places.")
    return int(amount * 100)


class SavingsStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS goal (
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    name TEXT NOT NULL,
                    target_paise INTEGER NOT NULL,
                    deadline TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS savings (
                    id INTEGER PRIMARY KEY,
                    request_id TEXT UNIQUE NOT NULL,
                    amount_paise INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def create_goal(self, name, target, deadline):
        name = name.strip()
        if not 1 <= len(name) <= 80:
            raise ValueError("Give your goal a name of 1 to 80 characters.")
        paise = money_to_paise(target)
        try:
            due = date.fromisoformat(deadline)
        except ValueError:
            raise ValueError("Choose a valid target date.") from None
        if due <= today():
            raise ValueError("Choose a target date after today.")
        with closing(self.connect()) as db, db:
            try:
                db.execute("INSERT INTO goal VALUES (1, ?, ?, ?)", (name, paise, due.isoformat()))
            except sqlite3.IntegrityError:
                raise ValueError("You already have a goal. Refresh to see it.") from None
        return self.snapshot()

    def add_savings(self, amount, request_id):
        paise = money_to_paise(amount)
        with closing(self.connect()) as db, db:
            if not db.execute("SELECT id FROM goal").fetchone():
                raise ValueError("Create your goal first.")
            previous = db.execute("SELECT amount_paise FROM savings WHERE request_id = ?", (request_id,)).fetchone()
            if previous and previous["amount_paise"] != paise:
                raise ValueError("This request was already used for a different amount.")
            db.execute(
                "INSERT OR IGNORE INTO savings(request_id, amount_paise, created_at) VALUES (?, ?, ?)",
                (request_id, paise, datetime.now(IST).isoformat()),
            )
        return self.snapshot()

    def snapshot(self):
        with closing(self.connect()) as db:
            # One read transaction keeps the goal and ledger consistent.
            db.execute("BEGIN")
            goal = db.execute("SELECT * FROM goal").fetchone()
            entries = [dict(row) for row in db.execute("SELECT id, amount_paise, created_at FROM savings ORDER BY id DESC")]
        total = sum(entry["amount_paise"] for entry in entries)
        result = {"goal": dict(goal) if goal else None, "entries": entries, "saved_paise": total, "today": today().isoformat()}
        if goal:
            remaining = max(0, goal["target_paise"] - total)
            days = max(0, (date.fromisoformat(goal["deadline"]) - today()).days)
            weeks = (days + 6) // 7
            result.update(
                remaining_paise=remaining,
                progress_percent=round(total / goal["target_paise"] * 100, 1),
                weeks_left=weeks,
                suggested_weekly_paise=(remaining + weeks - 1) // weeks if weeks else None,
            )
        return result
