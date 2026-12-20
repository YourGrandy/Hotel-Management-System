"""Demo card payment rules, shared by the desktop payment dialog (gui/payment.py)
and the API used by the mobile app. Card details are only checked, never stored."""
import datetime
import re

from services import i18n


CARD_METHOD = "Credit/Debit Card"
HOTEL_METHOD = "Pay at Hotel"


def expiry_dropdown_options(today=None):
    today = today or datetime.date.today()
    months = [f"{month:02d}" for month in range(1, 13)]
    years = [f"{year % 100:02d}" for year in range(today.year, today.year + 11)]
    return months, years


def validate_card_details(cardholder, card_number, expiry, cvv, today=None):
    if not cardholder.strip():
        return i18n.t("card_name_required")

    normalized_number = card_number.replace(" ", "")
    if not re.fullmatch(r"[0-9]{16}", normalized_number):
        return i18n.t("card_number_invalid")

    match = re.fullmatch(r"([0-9]{2})/([0-9]{2})", expiry.strip())
    if not match:
        return i18n.t("card_expiry_invalid")

    month = int(match.group(1))
    year = 2000 + int(match.group(2))
    today = today or datetime.date.today()
    if month < 1 or month > 12:
        return i18n.t("card_expiry_invalid")
    if (year, month) < (today.year, today.month):
        return i18n.t("card_expired")

    if not re.fullmatch(r"[0-9]{3,4}", cvv.strip()):
        return i18n.t("card_cvv_invalid")
    return None
