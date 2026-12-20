import re
from datetime import date, datetime
# date returtns the day whereas datetime returns the day + hours like 2026-11-12 10:22

from services.phone import validate_international_phone_number

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HotelError(Exception):
    pass

def parse_date(text):
    if isinstance(text, date):
        return text
    return datetime.strptime(str(text).strip(), "%Y-%m-%d").date()


def validate_guest_details(full_name: str, email: str, phone: str):
    clean_name = " ".join(full_name.strip().split())
    if len(clean_name.split()) < 2:
        raise ValueError("Please enter both first and last name.")
    if sum(ch.isalpha() for ch in clean_name) < 2:
        raise ValueError("Please enter a valid full name (at least 2 letters).")
    validate_contact(email, phone)


def validate_contact(email: str, phone: str):
    clean_email = email.strip().lower()
    clean_phone = phone.strip()

    if not EMAIL_PATTERN.match(clean_email):
        raise ValueError("Please enter a valid email address (e.g. name@example.com).")

    digits = [ch for ch in clean_phone if ch.isdigit()]
    if len(digits) < 6 or not re.match(r"^[0-9+\-\s()]+$", clean_phone):
        raise ValueError("Please enter a valid phone number (at least 6 digits).")
    phone_error = validate_international_phone_number(clean_phone)
    if phone_error:
        raise ValueError(phone_error)
