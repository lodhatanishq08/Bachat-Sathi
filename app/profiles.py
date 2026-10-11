"""Private demo profiles; phone numbers are HMAC lookup keys, never log fields."""
from contextlib import closing
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
import unicodedata

from app.planning import amount, nonnegative_money
from app.savings import SavingsStore


FIELDS = ("name", "age", "profession", "monthly_income", "goal", "unnecessary_expenses", "additional_information")
QUESTIONS = {
    "name": "Aapka naam kya hai?",
    "age": "Aapki umar kitni hai? Chahein toh yeh sawaal chhod sakte hain.",
    "profession": "Aap kya kaam karte hain? Ghar sambhalte hain toh woh bhi bata sakte hain.",
    "monthly_income": "Aapki apni mahine ki aamdani kitni hai? Apni aamdani nahi hai toh bata dein; chahein toh skip bhi kar sakte hain.",
    "goal": "Aap kis cheez ke liye paise bachana chahte hain?",
    "unnecessary_expenses": "Aapko kahan lagta hai ki aapka paisa anavashyak kharch ho jaata hai?",
    "additional_information": "Kya aap kuch aur batana chahte hain? Nahi toh bas nahi keh dein.",
}


def normalized_number(value):
    if not isinstance(value, str) or len(value) > 32: return None
    value = re.sub(r"[ -]", "", value.strip())
    if re.fullmatch(r"[6-9][0-9]{9}", value): return "+91" + value
    if re.fullmatch(r"0[6-9][0-9]{9}", value): return "+91" + value[1:]
    if re.fullmatch(r"91[6-9][0-9]{9}", value): return "+" + value
    return value if re.fullmatch(r"\+[1-9][0-9]{7,14}", value) else None


def matching_name(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


class CallerProfiles:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.ledgers = self.path.with_suffix(".callers")
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS caller_profile_meta (id INTEGER PRIMARY KEY CHECK(id=1), salt TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS caller_profiles (caller_key TEXT PRIMARY KEY, details TEXT NOT NULL);
            """)
            db.execute("INSERT OR IGNORE INTO caller_profile_meta VALUES (1, ?)", (secrets.token_hex(32),))
            self.salt = bytes.fromhex(db.execute("SELECT salt FROM caller_profile_meta WHERE id=1").fetchone()[0])

    def connect(self): return sqlite3.connect(self.path, timeout=10)

    def bind(self, number):
        number = normalized_number(number)
        key = hmac.new(self.salt, number.encode(), hashlib.sha256).hexdigest() if number else None
        return ProfileContext(self, key)

    def bind_browser(self, ledger):
        return ProfileContext(self, "local-browser", ledger=ledger, require_name=False)


class ProfileContext:
    def __init__(self, manager, key, ledger=None, require_name=True):
        self.manager, self.key = manager, key
        self.details = {"answers": {}, "complete": False}
        if key:
            with closing(manager.connect()) as db:
                row = db.execute("SELECT details FROM caller_profiles WHERE caller_key=?", (key,)).fetchone()
                if row: self.details = json.loads(row[0])
        self.identity_confirmed = not (require_name and self.details["answers"].get("name"))
        self.temporary = None
        self._ledger = ledger

    @property
    def ledger(self):
        if not self.identity_confirmed: raise ValueError("Confirm your name before using saved details.")
        if self._ledger is None:
            if self.key:
                path = self.manager.ledgers / f"{self.key}.sqlite3"
            else:
                self.temporary = tempfile.TemporaryDirectory(prefix="bachat-call-")
                path = Path(self.temporary.name) / "session.sqlite3"
            self._ledger = SavingsStore(path)
        return self._ledger

    def close(self):
        if self.temporary: self.temporary.cleanup()

    def flush(self):
        if self.key:
            with closing(self.manager.connect()) as db, db:
                db.execute("INSERT INTO caller_profiles VALUES (?, ?) ON CONFLICT(caller_key) DO UPDATE SET details=excluded.details",
                           (self.key, json.dumps(self.details, ensure_ascii=False)))

    def state(self):
        if not self.identity_confirmed:
            return {"status": "confirm_returning_name", "question": "Is number par pehle ek profile bani thi. Aapka naam kya hai?"}
        next_field = next((field for field in FIELDS if field not in self.details["answers"]), None)
        return {"status": "complete" if self.details["complete"] else "collecting" if next_field else "needs_confirmation",
                "answers": dict(self.details["answers"]), "next_field": next_field,
                "question": QUESTIONS.get(next_field), "persistent": bool(self.key)}

    def confirm_name(self, name):
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError("Please say your name or preferred name.")
        expected = self.details["answers"].get("name", "")
        if not self.identity_confirmed and matching_name(name) != matching_name(expected):
            # Shared phone: never reveal or overwrite another person's profile/ledger.
            self.key = None
            self._ledger = None
            self.details = {"answers": {}, "complete": False}
            self.identity_confirmed = True
            return {**self.state(), "message": "We will start a separate profile for this call only; the existing profile has not been changed."}
        self.identity_confirmed = True
        return self.state()

    def save_answer(self, field, value):
        state = self.state()
        if not self.identity_confirmed: raise ValueError("Confirm your name first.")
        if field not in FIELDS or (field != state["next_field"] and field not in self.details["answers"]):
            raise ValueError("Ask the next profile question before saving its answer.")
        if not isinstance(value, str) or len(value) > 500 or any(ord(char) < 32 for char in value):
            raise ValueError("Please give a short answer without control characters.")
        value = value.strip()
        if value == "skip":
            if field == "name": raise ValueError("Please give a preferred name or alias.")
            answer = None
        elif not value:
            raise ValueError("Please give an answer or explicitly skip the question.")
        elif field == "age":
            if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= 120:
                raise ValueError("Please give an age from 1 to 120, or skip.")
            answer = int(value)
        elif field == "monthly_income":
            answer = amount(nonnegative_money(value))
        else:
            limit = 100 if field in ("name", "profession") else 500
            if len(value) > limit: raise ValueError("Please shorten this answer.")
            answer = value
        self.details["answers"][field] = answer
        self.details["complete"] = False
        self.flush()
        return self.state()

    def complete(self):
        if self.state()["status"] != "needs_confirmation": raise ValueError("Finish the profile questions first.")
        self.details["complete"] = True
        self.flush()
        return self.state()
