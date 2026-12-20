from __future__ import annotations


class GuestManager:
    """Guest history (CRM): guests are not stored separately, they are collected from reservations."""

    def __init__(self, reservations):
        self.reservations = reservations

    def guest_history(self) -> list[dict]:
        by_guest: dict[str, dict] = {}
        for r in self.reservations.load_reservations():
            key = (r.guest.email or r.guest.phone or r.guest.full_name).strip().lower()
            if not key:
                continue
            entry = by_guest.setdefault(
                key,
                {
                    "name": r.guest.full_name,
                    "email": r.guest.email,
                    "phone": r.guest.phone,
                    "stays": 0,
                    "cancelled": 0,
                    "total_nights": 0,
                    "total_spend": 0.0,
                    "last_stay": r.check_in,
                },
            )
            if r.guest.full_name and not entry["name"]:
                entry["name"] = r.guest.full_name
            if r.status == "cancelled":
                entry["cancelled"] += 1
            else:
                entry["stays"] += 1
                entry["total_nights"] += r.nights
                entry["total_spend"] = round(entry["total_spend"] + r.total_price, 2)
                if str(r.check_in) > str(entry["last_stay"]):
                    entry["last_stay"] = r.check_in

        result = []
        for g in by_guest.values():
            g["tier"] = "VIP" if (g["stays"] >= 2 or g["total_spend"] >= 500) else "Standard"
            result.append(g)
        result.sort(key=lambda x: (-x["total_spend"], -x["stays"]))
        return result
