import base64
from contextlib import closing
from datetime import timedelta
import json
from pathlib import Path
import tempfile
import unittest

from app.onboarding import PersonalizedVoiceService
from app.profiles import CallerProfiles, FIELDS, normalized_number
from app.savings import SavingsStore, today
from app.voice import VoiceSession, DEFAULT_MODEL
from app.exotel import ExotelPeer, PhoneVoiceService
from tests.test_exotel import Socket


ANSWERS = dict(zip(FIELDS, ("Sunita", "35", "Homemaker", "0", "Daughter's education", "Eating out", "skip")))
CALLER_A = "+919876543210"
CALLER_B = "+919876543211"


class ProfilesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.legacy = SavingsStore(Path(self.folder.name) / "phone.sqlite3")
        self.legacy.create_goal("Legacy demo", "6000", (today() + timedelta(days=28)).isoformat())
        self.legacy.add_savings("50", "legacy")
        self.manager = CallerProfiles(self.legacy.path)
        self.context = self.manager.bind(CALLER_A)
        self.service = PersonalizedVoiceService(self.legacy)
        self.session = VoiceSession(profile_context=self.context, user_turn=1)
        self.counter = 0

    def action(self, name, args=None):
        self.counter += 1
        return self.service.execute(self.session, str(self.counter), name, args or {})

    def fill(self):
        for field, value in ANSWERS.items():
            result = self.action("save_profile_answer", {"field": field, "value": value})
            self.assertNotEqual(result["status"], "error")

    def finish(self):
        proposal = self.action("prepare_profile_confirmation")
        self.service.observe_content(self.session, {"outputTranscription": {"text": "Please confirm the profile."}, "turnComplete": True})
        self.service.observe_content(self.session, {"inputTranscription": {"text": "Yes"}})
        return self.action("confirm_profile", {"confirmation_id": proposal["confirmation_id"]})

    def test_first_call_order_zero_income_optional_fields_and_explicit_confirmation(self):
        self.assertEqual(self.context.state()["next_field"], "name")
        self.assertEqual(self.action("save_profile_answer", {"field": "monthly_income", "value": "0"})["status"], "error")
        self.assertEqual(self.action("prepare_profile_confirmation")["status"], "error")
        self.fill()
        self.assertEqual(self.context.state()["answers"]["monthly_income"], "0.00")
        self.assertIsNone(self.context.state()["answers"]["additional_information"])
        self.assertEqual(self.context.state()["status"], "needs_confirmation")
        proposal = self.action("prepare_profile_confirmation")
        self.assertEqual(self.action("confirm_profile", {"confirmation_id": proposal["confirmation_id"]})["status"], "error")
        self.assertFalse(self.context.details["complete"])
        self.assertEqual(self.finish()["status"], "complete")

    def test_returning_caller_resumes_after_name_check_without_exposing_saved_details(self):
        self.action("save_profile_answer", {"field": "name", "value": "Sunita"})
        self.action("save_profile_answer", {"field": "age", "value": "35"})
        context = CallerProfiles(self.legacy.path).bind("09876543210")
        self.assertEqual(context.state()["status"], "confirm_returning_name")
        self.assertNotIn("Sunita", json.dumps(context.state()))
        with self.assertRaises(ValueError): context.ledger
        self.assertEqual(context.confirm_name("  SUNITA  ")["next_field"], "profession")
        for field in FIELDS[2:]: context.save_answer(field, ANSWERS[field])
        context.complete()
        returning = self.manager.bind(CALLER_A)
        self.assertEqual(returning.confirm_name("Sunita")["status"], "complete")
        self.assertIsNone(returning.state()["next_field"])

    def test_separate_callers_never_share_profile_or_legacy_ledger(self):
        self.fill(); self.finish()
        self.assertEqual(self.action("create_personal_goal", {"name": "Education", "target": "100000", "months": "3"})["status"], "goal_created")
        self.context.ledger.add_savings("30", "same-request")
        other = self.manager.bind(CALLER_B)
        self.assertEqual(other.state()["answers"], {})
        self.assertIsNone(other.ledger.snapshot()["goal"])
        self.assertEqual(other.ledger.snapshot()["saved_paise"], 0)
        self.assertEqual(self.legacy.snapshot()["saved_paise"], 5000)
        self.assertEqual(self.legacy.snapshot()["goal"]["name"], "Legacy demo")
        returning = self.manager.bind(CALLER_A)
        returning.confirm_name("Sunita")
        self.assertEqual(returning.ledger.snapshot()["saved_paise"], 3000)
        with closing(self.manager.connect()) as db:
            rows = json.dumps(db.execute("SELECT * FROM caller_profiles").fetchall())
        self.assertNotIn(CALLER_A, rows)
        self.assertNotIn(CALLER_B, rows)

    def test_shared_phone_name_mismatch_preserves_original_and_uses_temporary_profile(self):
        self.fill(); self.finish()
        different = self.manager.bind(CALLER_A)
        state = different.confirm_name("Another user")
        self.assertFalse(state["persistent"])
        self.assertNotIn("Sunita", json.dumps(state))
        different.save_answer("name", "Another user")
        self.assertIsNone(different.ledger.snapshot()["goal"])
        path = different.ledger.path
        different.close()
        self.assertFalse(path.exists())
        self.assertEqual(self.manager.bind(CALLER_A).confirm_name("Sunita")["status"], "complete")

    def test_anonymous_metadata_never_binds_a_shared_identity(self):
        for value in (None, "PRIVATE-UNKNOWN", {}, "", "PRIVATE+919876543210"):
            self.assertIsNone(normalized_number(value))
            context = self.manager.bind(value)
            self.assertFalse(context.state()["persistent"])
            context.save_answer("name", "Anonymous")
            self.assertIsNone(context.ledger.snapshot()["goal"])
            context.close()
        self.assertEqual(normalized_number("98765 43210"), CALLER_A)
        self.assertEqual(normalized_number("919876543210"), CALLER_A)

    def test_correction_invalidates_profile_confirmation_and_interruption_cannot_confirm(self):
        self.fill()
        old = self.action("prepare_profile_confirmation")
        self.service.observe_content(self.session, {"outputTranscription": {"text": "Profile?"}})
        self.service.observe_content(self.session, {"interrupted": True, "turnComplete": True})
        self.service.observe_content(self.session, {"inputTranscription": {"text": "Wait"}})
        self.assertEqual(self.action("confirm_profile", {"confirmation_id": old["confirmation_id"]})["status"], "error")
        self.action("save_profile_answer", {"field": "age", "value": "36"})
        self.assertEqual(self.action("confirm_profile", {"confirmation_id": old["confirmation_id"]})["status"], "error")
        self.assertEqual(self.finish()["answers"]["age"], 36)

    def test_invalid_answers_and_unconfirmed_profile_cannot_create_financial_goal(self):
        self.action("save_profile_answer", {"field": "name", "value": "Sunita"})
        for value in ("-1", "200", "35.5", "PRIVATE\nDATA"):
            self.assertEqual(self.action("save_profile_answer", {"field": "age", "value": value})["status"], "error")
        self.action("save_profile_answer", {"field": "age", "value": "skip"})
        self.action("save_profile_answer", {"field": "profession", "value": "Homemaker"})
        for value in ("NaN", "-20", "100.001"):
            self.assertEqual(self.action("save_profile_answer", {"field": "monthly_income", "value": value})["status"], "error")
        self.assertEqual(self.action("create_personal_goal", {"name": "Education", "target": "100000", "months": "3"})["status"], "error")
        self.assertEqual(self.action("prepare_savings", {"amount": "30"})["status"], "error")

    def test_personal_goal_calendar_months_and_confirmation_for_savings(self):
        self.fill(); self.finish()
        self.action("create_personal_goal", {"name": "Education", "target": "100000", "months": "3"})
        target = self.context.ledger.snapshot()["goal"]
        self.assertGreater(target["deadline"], today().isoformat())
        pending = self.action("prepare_savings", {"amount": "30"})
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": pending["confirmation_id"]})["status"], "error")
        self.service.observe_content(self.session, {"outputTranscription": {"text": "Confirm thirty?"}, "turnComplete": True})
        self.session.speech_samples += 1600
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": pending["confirmation_id"]})["status"], "saved")
        self.assertEqual(self.legacy.snapshot()["saved_paise"], 5000)

    def test_profile_setup_keeps_risky_advice_fallback_available(self):
        self.fill()
        pending = self.action("prepare_profile_confirmation")
        self.assertFalse(self.action("offer_live_associate")["connected"])
        self.assertIsNone(self.session.profile_confirmation)
        self.assertEqual(self.action("confirm_profile", {"confirmation_id": pending["confirmation_id"]})["status"], "error")
        self.assertEqual(self.action("request_live_associate")["status"], "human_help_unavailable")
        self.assertEqual(self.context.state()["status"], "needs_confirmation")

    def test_browser_identity_preserves_existing_local_ledger(self):
        context = self.manager.bind_browser(self.legacy)
        self.assertIs(context.ledger, self.legacy)
        self.assertEqual(context.state()["next_field"], "name")


class PhoneProfileTests(unittest.IsolatedAsyncioTestCase):
    async def test_profile_completion_requires_playback_ack_then_new_user_speech(self):
        with tempfile.TemporaryDirectory() as folder:
            legacy = SavingsStore(Path(folder) / "phone.sqlite3")
            context = CallerProfiles(legacy.path).bind(CALLER_A)
            for field, value in ANSWERS.items(): context.save_answer(field, value)
            service = PhoneVoiceService(legacy)
            session = VoiceSession(profile_context=context, user_turn=1)
            proposal = service.execute(session, "prepare-profile", "prepare_profile_confirmation", {})
            socket = Socket(); peer = ExotelPeer(socket, "stream", 16000); peer.session = session
            content = {"outputTranscription": {"text": "Please confirm the profile."}, "turnComplete": True}
            service.observe_content(session, content)
            await peer.send_json({"type": "content", "content": content})
            session.user_turn = 2
            args = {"confirmation_id": proposal["confirmation_id"]}
            self.assertEqual(service.execute(session, "early", "confirm_profile", args)["status"], "error")
            await socket.messages.put(json.dumps({"event": "mark", "mark": socket.sent[-1]["mark"]}))
            await socket.messages.put('{"event":"stop"}')
            await peer.receive_text()
            self.assertTrue(session.profile_confirmation["readback_complete"])
            session.speech_samples += 1600
            self.assertEqual(service.execute(session, "late", "confirm_profile", args)["status"], "complete")

    async def test_profile_factory_and_tools_are_in_the_gemini_session(self):
        with tempfile.TemporaryDirectory() as folder:
            legacy = SavingsStore(Path(folder) / "phone.sqlite3")
            manager = CallerProfiles(legacy.path)
            peer = ExotelPeer(Socket(), "stream", 16000); peer.profile_context = manager.bind(CALLER_A)
            service = PhoneVoiceService(legacy, profile_factory=lambda socket: socket.profile_context)
            session = service.create_session(peer)
            self.assertIs(peer.session, session)
            config = service.config_for(DEFAULT_MODEL, session)
            names = {tool["name"] for tool in config["tools"][0]["functionDeclarations"]}
            self.assertTrue({"get_profile", "save_profile_answer", "confirm_profile", "calculate_savings_plan"}.issubset(names))
            self.assertNotIn(CALLER_A, json.dumps(config))
            self.assertIn("Aapka naam kya hai?", service.greeting_for(session))
