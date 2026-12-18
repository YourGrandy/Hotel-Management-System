from __future__ import annotations

import datetime
from services import i18n


def nightly_rate(base_price: float, day: datetime.date) -> tuple[float, list[str]]:
    """Dinamik ve sezonluk gecelik fiyat hesaplar.
    - Hafta sonu (Cuma & Cumartesi): +%15
    - Yüksek sezon (Haziran–Ağustos & 20 Aralık–5 Ocak): +%20
    - Düşük sezon (Kasım & Şubat): -%10
    """
    mult = 1.0
    tags: list[str] = []

    if day.weekday() in (4, 5):  # Friday, Saturday
        mult *= 1.15
        tags.append("weekend")

    is_summer = day.month in (6, 7, 8)
    is_newyear = (day.month == 12 and day.day >= 20) or (day.month == 1 and day.day <= 5)
    is_low = day.month in (2, 11)

    if is_summer or is_newyear:
        mult *= 1.20
        tags.append("high_season")
    elif is_low:
        mult *= 0.90
        tags.append("low_season")

    return round(float(base_price) * mult, 2), tags


def calculate_stay_price(base_price: float, checkin: datetime.date, checkout: datetime.date) -> dict:
    nights = max(1, (checkout - checkin).days)
    total = 0.0
    all_tags: list[str] = []
    breakdown = []

    for i in range(nights):
        d = checkin + datetime.timedelta(days=i)
        rate, tags = nightly_rate(base_price, d)
        total += rate
        for tg in tags:
            if tg not in all_tags:
                all_tags.append(tg)
        breakdown.append((d, rate, tags))

    total = round(total, 2)
    avg_nightly = round(total / nights, 2)
    return {
        "nights": nights,
        "total": total,
        "avg_nightly": avg_nightly,
        "tags": all_tags,
        "breakdown": breakdown,
    }


def format_pricing_tags(tags: list[str]) -> str:
    if not tags:
        return "Standart Tarife" if i18n.get_lang() == "tr" else "Standard Rate"
    tr = i18n.get_lang() == "tr"
    labels = {
        "weekend": "Hafta Sonu +%15" if tr else "Weekend +15%",
        "high_season": "Yüksek Sezon +%20" if tr else "High Season +20%",
        "low_season": "Düşük Sezon -%10" if tr else "Low Season -10%",
    }
    return " · ".join(labels.get(tg, tg) for tg in tags)
