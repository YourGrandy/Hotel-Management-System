import unittest

from gui.number_input import format_digits, format_phone
from services.phone import PHONE_COUNTRY_DETAILS, validate_local_phone_number


class NumberInputTests(unittest.TestCase):
    def test_phone_examples_and_limits(self):
        for option, country in PHONE_COUNTRY_DETAILS.items():
            with self.subTest(option=option):
                example = country["example"]
                digits = example.replace(" ", "")
                self.assertEqual(format_phone(digits, option), example)
                full = country["dial_code"] + " " + example
                self.assertEqual(format_phone(full, option), example)
                self.assertEqual(format_phone(full.replace(" ", "")), full)

                maximum = country["maximum_digits"]
                local = format_phone(digits + "99999", option)
                self.assertEqual(len(local.replace(" ", "")), maximum)
                self.assertIsNone(validate_local_phone_number(option, local))
                self.assertEqual(format_phone(full + "99999"), country["dial_code"] + " " + local)

    def test_country_change_regroups_and_limits_the_current_number(self):
        number = format_phone("(532) 123-45-67", "TR +90")
        self.assertEqual(number, "532 123 45 67")
        self.assertEqual(format_phone(number, "BA +387"), "53 212 3456")

    def test_empty_and_partial_numbers_do_not_end_with_spaces(self):
        self.assertEqual(format_phone("", "TR +90"), "")
        self.assertEqual(format_phone("532", "TR +90"), "532")
        self.assertEqual(format_phone("+90"), "+90")
        self.assertEqual(format_digits("0000", (4, 4, 4), 16), "0000")

    def test_card_and_security_code_preserve_leading_zeros_and_limit_paste(self):
        self.assertEqual(
            format_digits("0123-4567 8901 23456", (4, 4, 4), 16),
            "0123 4567 8901 2345",
        )
        self.assertEqual(format_digits("0A12 34", (), 4), "0123")
