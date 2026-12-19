from collections import defaultdict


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
