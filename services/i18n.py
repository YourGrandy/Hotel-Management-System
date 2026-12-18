from __future__ import annotations

_LANG = "tr"          # "tr" or "en"
_CURRENCY = "BRANCH"  # "BRANCH" (selected hotel currency), "USD", "TRY", "EUR"

CURRENCY_META = {
    "USD": ("$", 1.0, 2),
    "TRY": ("₺", 35.5, 0),
    "EUR": ("€", 0.92, 2),
}

TRANSLATIONS = {
    "tr": {
        "nav_home": "Ana Sayfa",
        "nav_rooms": "Odalar",
        "nav_destinations": "Şubeler",
        "nav_reviews": "Yorumlar & Destek",
        "nav_my_res": "Rezervasyonum",
        "nav_contact": "İletişim",
        "nav_admin": "Yönetici",
        "available": "Müsait",
        "all_rooms": "Tüm Odalar",
        "reserve": "Rezerve Et",
        "sold_out": "Dolu",
        "per_night": " / gece",
        "find_res": "Rezervasyon Bul",
        "pdf_qr": "PDF / QR Fiş",
        "edit_booking": "Düzenle",
        "cancel_booking": "İptal Et",
        "rate_us_title": "Bizi Değerlendirin",
        "support_title": "7/24 Müşteri Hizmetleri",
        "send_review": "Yorumu Gönder",
        "send_ticket": "Destek Talebi Gönder",
        "status_active": "AKTİF",
        "status_checked_in": "GİRİŞ YAPILDI",
        "status_checked_out": "ÇIKIŞ YAPILDI",
        "status_completed": "TAMAMLANDI",
        "status_cancelled": "İPTAL",
    },
    "en": {
        "nav_home": "Home",
        "nav_rooms": "Rooms",
        "nav_destinations": "Destinations",
        "nav_reviews": "Reviews & Support",
        "nav_my_res": "My Reservation",
        "nav_contact": "Contact",
        "nav_admin": "Admin",
        "available": "Available",
        "all_rooms": "All Rooms",
        "reserve": "Reserve",
        "sold_out": "Sold Out",
        "per_night": " / night",
        "find_res": "Find Reservation",
        "pdf_qr": "PDF / QR Receipt",
        "edit_booking": "Edit Booking",
        "cancel_booking": "Cancel Booking",
        "rate_us_title": "Rate Your Stay",
        "support_title": "24/7 Customer Support",
        "send_review": "Submit Review",
        "send_ticket": "Send Support Ticket",
        "status_active": "ACTIVE",
        "status_checked_in": "CHECKED IN",
        "status_checked_out": "CHECKED OUT",
        "status_completed": "COMPLETED",
        "status_cancelled": "CANCELLED",
    },
}


def get_lang() -> str:
    return _LANG


def set_lang(lang: str):
    global _LANG
    if lang.lower() in ("tr", "en"):
        _LANG = lang.lower()


def get_currency() -> str:
    return _CURRENCY


def set_currency(code: str):
    global _CURRENCY
    up = code.upper()
    if up in ("BRANCH", "USD", "TRY", "EUR"):
        _CURRENCY = up


def t(key: str, default: str = "") -> str:
    return TRANSLATIONS.get(_LANG, TRANSLATIONS["en"]).get(key, default or key)


def status_label(status: str) -> str:
    return t(f"status_{str(status).lower()}", str(status).upper())


def format_price(usd_amount: float, branch=None) -> str:
    val = float(usd_amount)
    if _CURRENCY == "BRANCH" and branch is not None:
        return branch.format_price(val)
    code = _CURRENCY if _CURRENCY in CURRENCY_META else "USD"
    sym, rate, dec = CURRENCY_META[code]
    converted = val * rate
    if code == "TRY":
        return f"{converted:,.{dec}f} {sym}"
    return f"{sym}{converted:,.{dec}f}"
