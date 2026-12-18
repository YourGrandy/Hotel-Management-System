import re
import unittest

from services.phone import (
    PHONE_COUNTRIES,
    PHONE_COUNTRY_DETAILS,
    PHONE_COUNTRY_OPTIONS,
    combine_phone_number,
    validate_local_phone_number,
)
from services import i18n
from services.hotel_system import HotelSystem


class PhoneCountryCodeTests(unittest.TestCase):
    def test_phone_country_options_are_alphabetical_and_include_iso_codes(self):
        country_names = [country for country, _, _, _, _, _ in PHONE_COUNTRIES]
        self.assertEqual(country_names, sorted(country_names))

        options = PHONE_COUNTRY_OPTIONS
        for country_code, dial_code in (
            ("BA", "+387"),
            ("DE", "+49"),
            ("GB", "+44"),
            ("HR", "+385"),
            ("RS", "+381"),
            ("RU", "+7"),
            ("TR", "+90"),
            ("US", "+1"),
        ):
            self.assertTrue(any(f"{country_code} {dial_code}" in option for option in options))
        self.assertTrue(all(re.fullmatch(r"[A-Z]{2} \+\d+", option) for option in options))

    def test_country_examples_match_their_configured_local_lengths(self):
        for _, option, _, example, _, _ in PHONE_COUNTRIES:
            with self.subTest(country=option):
                self.assertIsNone(validate_local_phone_number(option, example))

        self.assertEqual(
            PHONE_COUNTRY_DETAILS["TR +90"]["example"],
            "532 123 45 67",
        )

    def test_phone_number_uses_selected_dial_code_and_preserves_local_number(self):
        self.assertEqual(
            combine_phone_number("BA +387", "61 123 456"),
            "+387 61 123 456",
        )
        self.assertEqual(combine_phone_number("DE +49", "  "), "")

    def test_local_phone_rejects_non_digits_and_wrong_country_length(self):
        self.assertEqual(
            validate_local_phone_number("BA +387", "61 123 45x"),
            i18n.t("phone_digits_invalid"),
        )
        self.assertEqual(
            validate_local_phone_number("TR +90", "532 123 456"),
            i18n.tf("phone_length_exact", length=10),
        )


class GuestNameValidationTests(unittest.TestCase):
    def setUp(self):
        self.original_language = i18n.get_lang()
        i18n.set_lang("en")

    def tearDown(self):
        i18n.set_lang(self.original_language)

    def test_guest_name_requires_two_words_and_has_localized_error(self):
        with self.assertRaises(ValueError) as context:
            HotelSystem.validate_guest_details(
                "Taylor",
                "taylor@example.com",
                "+387 61 123 456",
            )

        self.assertEqual(
            str(context.exception),
            "Please enter both first and last name.",
        )
        i18n.set_lang("tr")
        self.assertEqual(
            i18n.translate(str(context.exception)),
            "Lütfen adınızı ve soyadınızı girin.",
        )

    def test_guest_name_with_first_and_last_name_is_accepted(self):
        HotelSystem.validate_guest_details(
            "Taylor Guest",
            "taylor@example.com",
            "+387 61 123 456",
        )

    def test_service_validates_local_length_when_country_code_is_present(self):
        with self.assertRaises(ValueError) as context:
            HotelSystem.validate_contact("taylor@example.com", "+90 532 123 456")
        self.assertEqual(
            str(context.exception),
            "Local phone number for this country must be exactly 10 digits.",
        )
        HotelSystem.validate_contact("taylor@example.com", "+90 532 123 45 67")


if __name__ == "__main__":
    unittest.main()
