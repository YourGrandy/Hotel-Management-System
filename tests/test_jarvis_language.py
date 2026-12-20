import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services import i18n
from services.jarvis import JarvisAssistant
from gui.app import PAGES


class FakeHotel:
    def __init__(self):
        self.branch = FakeBranch()
        self.page = None
        self.isAdmin = False
        self.room = SimpleNamespace(id=202, name="Double", price=100, capacity=2)

    def get_branch(self, _branch_id):
        return self.branch

    def get_rooms_with_availability(self, *_args):
        return [(self.room, True)]

    def get_available_rooms(self, *_args):
        return [self.room]

    def calculate_stay_price(self, _price, checkin, checkout):
        nights = (checkout - checkin).days
        return {"nights": nights, "total": nights * 100}


class FakeBranch:
    id = "turkey"
    city = "Istanbul"
    country = "Turkey"
    address = "Example Street"
    phone = "+90 555 000 0000"

    @staticmethod
    def format_price(amount):
        return f"${amount:.2f}"


class JarvisLanguageTests(unittest.TestCase):
    def setUp(self):
        self.original_language = i18n.get_lang()
        self.original_currency = i18n.get_currency()
        i18n.set_lang("en")
        self.assistant = object.__new__(JarvisAssistant)
        self.assistant.hotel = FakeHotel()
        self.assistant.app = None
        self.assistant.voice_enabled = True
        self.assistant.context = {
            "last_room_type": None,
            "last_guests": None,
            "last_checkin": None,
            "last_checkout": None,
            "last_room_id": None,
            "last_res_id": None,
        }
        self.assistant.last_speech = ""

    def tearDown(self):
        i18n.set_lang(self.original_language)
        i18n.set_currency(self.original_currency)

    def test_english_booking_command_returns_booking_action_and_english_reply(self):
        with patch.object(self.assistant, "_gemini_response") as gemini:
            reply, action = self.assistant.respond("Book room 202 for 2 guests tomorrow")

        self.assertIn("Opening the booking form", reply)
        self.assertEqual(action["start_booking"]["room_id"], 202)
        self.assertEqual(action["start_booking"]["guests"], 2)
        gemini.assert_not_called()
        self.assertEqual(
            action["start_booking"]["checkin"],
            (datetime.date.today() + datetime.timedelta(days=1)).isoformat(),
        )

    def test_language_switch_to_turkish_updates_language_and_requests_refresh(self):
        reply, action = self.assistant.respond("Switch to Turkish")

        self.assertEqual(i18n.get_lang(), "tr")
        self.assertIn("Türkçe", reply)
        self.assertEqual(action, {"refresh": True})

    def test_currency_commands_only_offer_the_supported_currencies(self):
        for language, command, currency in (
            ("en", "show prices in rubles", "RUB"),
            ("en", "show prices in BAM", "BAM"),
            ("tr", "ruble yap", "RUB"),
            ("tr", "bam yap", "BAM"),
        ):
            with self.subTest(language=language, currency=currency):
                i18n.set_lang(language)
                reply, action = self.assistant.respond(command)
                self.assertEqual(i18n.get_currency(), currency)
                self.assertEqual(action, {"refresh": True})
                self.assertIn(currency, reply)

        i18n.set_lang("en")
        i18n.set_currency("TRY")
        reply, _action = self.assistant.respond("show prices in USD")
        self.assertEqual(i18n.get_currency(), "TRY")
        self.assertIn("unavailable", reply)

    def test_home_commands_return_to_customer_panel(self):
        for language, command in (("en", "go home"), ("tr", "ana ekran")):
            with self.subTest(language=language):
                i18n.set_lang(language)
                _reply, action = self.assistant.respond(command)
                self.assertEqual(action, {"navigate": "customer"})

    def test_welcome_screen_is_not_an_active_page(self):
        self.assertNotIn("welcome", PAGES)


if __name__ == "__main__":
    unittest.main()
