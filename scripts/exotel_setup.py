"""Generate adapter credentials locally and optionally write its private URL."""
import argparse
from datetime import timedelta
import os
from pathlib import Path
import secrets
import sys
from urllib.parse import quote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import dotenv_values
from app.voice import ROOT
from app.savings import SavingsStore, today

parser = argparse.ArgumentParser()
parser.add_argument("--public-url", help="The https://... tunnel base URL, no credentials")
args = parser.parse_args()
env_path = ROOT / ".env"
values = dotenv_values(env_path)
for name in ("EXOTEL_WS_USER", "EXOTEL_WS_PASSWORD", "EXOTEL_PHONE_DB"):
    if os.environ.get(name): values[name] = os.environ[name]
new = {}
if not values.get("EXOTEL_WS_USER"): new["EXOTEL_WS_USER"] = "saathi"
if not values.get("EXOTEL_WS_PASSWORD"): new["EXOTEL_WS_PASSWORD"] = secrets.token_urlsafe(32)
if new:
    with env_path.open("a", encoding="utf-8") as file:
        file.write("\n# Dedicated phone WebSocket credentials; not Exotel API credentials.\n")
        for key, value in new.items(): file.write(f"{key}={value}\n")
    values.update(new)
if len(values["EXOTEL_WS_PASSWORD"]) < 32:
    raise SystemExit("EXOTEL_WS_PASSWORD must be at least 32 characters.")
if ":" in values["EXOTEL_WS_USER"]:
    raise SystemExit("EXOTEL_WS_USER cannot contain a colon.")
store = SavingsStore(values.get("EXOTEL_PHONE_DB") or ROOT / "data" / "phone-demo.sqlite3")
if not store.snapshot()["goal"]:
    store.create_goal("Demo school fees", "6000", (today() + timedelta(days=28)).isoformat())
print("Phone credentials ready in .env. Separate sample goal ready in phone-demo.sqlite3.")
if args.public_url:
    address = urlsplit(args.public_url)
    if address.scheme not in ("https", "wss") or not address.netloc or address.username or address.query or address.fragment or address.path not in ("", "/"):
        raise SystemExit("Supply only the HTTPS/WSS tunnel base URL.")
    url = f"wss://{quote(values['EXOTEL_WS_USER'], safe='')}:{quote(values['EXOTEL_WS_PASSWORD'], safe='')}@{address.netloc}/exotel/voice?sample-rate=16000"
    folder = ROOT / "tmp"
    folder.mkdir(exist_ok=True)
    (folder / "exotel-connection.txt").write_text(url + "\n", encoding="utf-8")
    print("Complete authenticated URL saved locally to tmp/exotel-connection.txt. Keep it private.")
