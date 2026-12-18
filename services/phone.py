import re

from services import i18n


PHONE_COUNTRIES = (
    ("Australia", "AU +61", "+61", "412 345 678", 9, 9),
    ("Austria", "AT +43", "+43", "664 123 4567", 10, 11),
    ("Belgium", "BE +32", "+32", "470 12 34 56", 9, 9),
    ("Bosnia and Herzegovina", "BA +387", "+387", "61 123 456", 8, 9),
    ("Brazil", "BR +55", "+55", "11 91234 5678", 10, 11),
    ("Canada", "CA +1", "+1", "416 555 0123", 10, 10),
    ("China", "CN +86", "+86", "138 0013 8000", 11, 11),
    ("Croatia", "HR +385", "+385", "91 234 5678", 8, 9),
    ("Czechia", "CZ +420", "+420", "601 123 456", 9, 9),
    ("Denmark", "DK +45", "+45", "20 12 34 56", 8, 8),
    ("France", "FR +33", "+33", "6 12 34 56 78", 9, 9),
    ("Germany", "DE +49", "+49", "1512 3456789", 10, 11),
    ("Greece", "GR +30", "+30", "691 234 5678", 10, 10),
    ("Hungary", "HU +36", "+36", "20 123 4567", 9, 9),
    ("India", "IN +91", "+91", "98765 43210", 10, 10),
    ("Ireland", "IE +353", "+353", "85 123 4567", 9, 9),
    ("Italy", "IT +39", "+39", "312 345 6789", 9, 10),
    ("Japan", "JP +81", "+81", "90 1234 5678", 10, 10),
    ("Netherlands", "NL +31", "+31", "6 12345678", 9, 9),
    ("Norway", "NO +47", "+47", "412 34 567", 8, 8),
    ("Poland", "PL +48", "+48", "512 345 678", 9, 9),
    ("Portugal", "PT +351", "+351", "912 345 678", 9, 9),
    ("Romania", "RO +40", "+40", "712 345 678", 9, 9),
    ("Russia", "RU +7", "+7", "912 345 6789", 10, 10),
    ("Serbia", "RS +381", "+381", "64 123 4567", 8, 9),
    ("South Korea", "KR +82", "+82", "10 1234 5678", 9, 10),
    ("Spain", "ES +34", "+34", "612 345 678", 9, 9),
    ("Sweden", "SE +46", "+46", "70 123 45 67", 7, 10),
    ("Switzerland", "CH +41", "+41", "76 123 45 67", 9, 9),
    ("Turkey", "TR +90", "+90", "532 123 45 67", 10, 10),
    ("Ukraine", "UA +380", "+380", "67 123 45 67", 9, 9),
    ("United Kingdom", "GB +44", "+44", "7400 123456", 10, 10),
    ("United States", "US +1", "+1", "202 555 0123", 10, 10),
)

PHONE_COUNTRY_OPTIONS = tuple(country[1] for country in PHONE_COUNTRIES)
PHONE_COUNTRY_DETAILS = {
    option: {
        "dial_code": dial_code,
        "example": example,
        "minimum_digits": minimum_digits,
        "maximum_digits": maximum_digits,
    }
    for _, option, dial_code, example, minimum_digits, maximum_digits in PHONE_COUNTRIES
}


def combine_phone_number(country_option, local_number):
    local_number = local_number.strip()
    if not local_number:
        return ""
    return f"{PHONE_COUNTRY_DETAILS[country_option]['dial_code']} {local_number}"


def validate_local_phone_number(country_option, local_number):
    details = PHONE_COUNTRY_DETAILS[country_option]
    digits = re.sub(r"[\s-]", "", local_number)
    if not re.fullmatch(r"[0-9]+", digits):
        return i18n.t("phone_digits_invalid")

    minimum = details["minimum_digits"]
    maximum = details["maximum_digits"]
    if len(digits) < minimum or len(digits) > maximum:
        if minimum == maximum:
            return i18n.tf("phone_length_exact", length=minimum)
        return i18n.tf("phone_length_range", minimum=minimum, maximum=maximum)
    return None


def validate_international_phone_number(phone):
    for _, option, dial_code, _, _, _ in sorted(
        PHONE_COUNTRIES,
        key=lambda country: len(country[2]),
        reverse=True,
    ):
        if phone.startswith(dial_code):
            local_number = phone[len(dial_code):].strip()
            return validate_local_phone_number(option, local_number)
    return None
