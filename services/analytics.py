from collections import defaultdict


class AnalyticsService:
    """Dashboard figures: occupancy of a day and overall statistics."""

    def __init__(self, availability, reservations, reviews, support):
        self.availability = availability
        self.reservations = reservations
        self.reviews = reviews
        self.support = support

    def occupancy(self, day):
        stat = self.availability.daily_status(day)
        occupied = sum(1 for _, r in stat if r)
        total = len(stat)
        return {
            "total": total,
            "occupied": occupied,
            "free": total - occupied,
            "rate": round(occupied / total * 100, 1) if occupied else 0.0,
        }

    def statistics(self):
        everything = self.reservations.load_reservations()
        paid = [r for r in everything if r.status != "cancelled"]
        avg_rating, _ = self.reviews.average_rating()
        open_tickets = sum(
            1 for tk in self.support.load_support_tickets() if tk.get("status") != "resolved"
        )

        return {
            "total_reservations": len(everything),
            "active": sum(1 for r in everything if r.status in ("active", "checked_in")),
            "checked_in": sum(1 for r in everything if r.status == "checked_in"),
            "checked_out": sum(1 for r in everything if r.status == "checked_out"),
            "completed": sum(1 for r in everything if r.status == "completed"),
            "cancelled": len(everything) - len(paid),
            "guests": sum(r.guests_count for r in paid),
            "revenue": round(sum(r.total_price for r in paid), 2),
            "avg_nights": round(sum(r.nights for r in paid) / len(paid), 1) if paid else 0,
            "avg_rating": avg_rating,
            "open_tickets": open_tickets,
        }


def calculate_analytics(reservations, branches):
    branch_names = {str(branch.id): branch.city for branch in branches}
    branch_stats = {
        branch_id: {
            "branch_id": branch_id,
            "city": city,
            "revenue": 0.0,
            "reservation_count": 0,
            "average_booking_value": 0.0,
            "_revenue_reservation_count": 0,
        }
        for branch_id, city in branch_names.items()
    }
    room_stats = defaultdict(
        lambda: {
            "room_id": None,
            "room_name": "",
            "reservation_count": 0,
            "cancelled_count": 0,
            "revenue": 0.0,
        }
    )
    status_counts = {"completed": 0, "active": 0, "cancelled": 0}
    revenue = 0.0
    lost_revenue = 0.0
    revenue_reservations = []

    for reservation in reservations:
        status = str(reservation.status).strip().lower()
        cancelled = status == "cancelled"
        completed = status == "completed"
        status_key = "cancelled" if cancelled else "completed" if completed else "active"
        status_counts[status_key] += 1

        amount = float(reservation.total_price)
        branch_id = str(reservation.branch_id)
        if branch_id not in branch_stats:
            branch_stats[branch_id] = {
                "branch_id": branch_id,
                "city": branch_id,
                "revenue": 0.0,
                "reservation_count": 0,
                "average_booking_value": 0.0,
                "_revenue_reservation_count": 0,
            }
        branch = branch_stats[branch_id]
        branch["reservation_count"] += 1

        room_id = str(reservation.room_id)
        room = room_stats[room_id]
        room["room_id"] = reservation.room_id
        room["room_name"] = reservation.room_name
        room["reservation_count"] += 1

        if cancelled:
            lost_revenue += amount
            room["cancelled_count"] += 1
            continue

        revenue += amount
        revenue_reservations.append(reservation)
        branch["revenue"] += amount
        branch["_revenue_reservation_count"] += 1
        room["revenue"] += amount

    for branch in branch_stats.values():
        count = branch.pop("_revenue_reservation_count")
        branch["average_booking_value"] = branch["revenue"] / count if count else 0.0
        branch["revenue"] = round(branch["revenue"], 2)
        branch["average_booking_value"] = round(branch["average_booking_value"], 2)

    total_count = len(reservations)
    cancelled_count = status_counts["cancelled"]
    revenue_count = len(revenue_reservations)
    return {
        "total_reservations": total_count,
        "total_revenue": round(revenue, 2),
        "cancelled_count": cancelled_count,
        "cancelled_percent": cancelled_count / total_count * 100 if total_count else 0.0,
        "lost_revenue": round(lost_revenue, 2),
        "average_booking_value": round(revenue / revenue_count, 2) if revenue_count else 0.0,
        "average_nights": (
            round(sum(reservation.nights for reservation in revenue_reservations) / revenue_count, 1)
            if revenue_count
            else 0.0
        ),
        "status_counts": status_counts,
        "branches": sorted(
            branch_stats.values(),
            key=lambda branch: (-branch["revenue"], branch["city"].lower()),
        ),
        "top_rooms": sorted(
            room_stats.values(),
            key=lambda room: (
                -room["reservation_count"],
                -room["cancelled_count"],
                str(room["room_id"]),
            ),
        )[:5],
    }
