import unittest
from types import SimpleNamespace

from services.analytics import calculate_analytics


def reservation(status, amount, nights, branch_id, room_id, room_name="Double"):
    return SimpleNamespace(
        status=status,
        total_price=amount,
        nights=nights,
        branch_id=branch_id,
        room_id=room_id,
        room_name=room_name,
    )


class AnalyticsCalculationTests(unittest.TestCase):
    def setUp(self):
        self.branches = [
            SimpleNamespace(id="sarajevo", city="Sarajevo"),
            SimpleNamespace(id="istanbul", city="Istanbul"),
        ]

    def test_kpis_exclude_cancelled_revenue_and_calculate_cancelled_share(self):
        reservations = [
            reservation("active", 100, 3, "sarajevo", 101),
            reservation("completed", 200, 1, "istanbul", 101),
            reservation("checked_in", 30, 2, "istanbul", 102, "Suite"),
            reservation("cancelled", 50, 2, "sarajevo", 102, "Suite"),
        ]

        result = calculate_analytics(reservations, self.branches)

        self.assertEqual(result["total_revenue"], 330)
        self.assertEqual(result["cancelled_count"], 1)
        self.assertEqual(result["cancelled_percent"], 25)
        self.assertEqual(result["lost_revenue"], 50)
        self.assertEqual(result["average_booking_value"], 110)
        self.assertEqual(result["average_nights"], 2)
        self.assertEqual(
            result["status_counts"],
            {"completed": 1, "active": 2, "cancelled": 1},
        )

    def test_branch_revenue_uses_completed_and_active_reservations(self):
        reservations = [
            reservation("active", 100, 2, "sarajevo", 101),
            reservation("cancelled", 80, 1, "sarajevo", 101),
            reservation("completed", 200, 4, "istanbul", 102),
        ]

        result = calculate_analytics(reservations, self.branches)
        by_city = {branch["city"]: branch for branch in result["branches"]}

        self.assertEqual(by_city["Sarajevo"]["revenue"], 100)
        self.assertEqual(by_city["Sarajevo"]["reservation_count"], 2)
        self.assertEqual(by_city["Sarajevo"]["average_booking_value"], 100)
        self.assertEqual(by_city["Istanbul"]["revenue"], 200)

    def test_top_five_rooms_include_cancellations_but_exclude_them_from_revenue(self):
        reservations = [
            reservation("active", 100, 1, "sarajevo", 101),
            reservation("cancelled", 200, 1, "sarajevo", 101),
            reservation("completed", 80, 1, "istanbul", 102, "Suite"),
        ]

        result = calculate_analytics(reservations, self.branches)
        rooms = {str(room["room_id"]): room for room in result["top_rooms"]}

        self.assertEqual(rooms["101"]["reservation_count"], 2)
        self.assertEqual(rooms["101"]["cancelled_count"], 1)
        self.assertEqual(rooms["101"]["revenue"], 100)
        self.assertEqual(rooms["102"]["revenue"], 80)

    def test_empty_reservations_return_zero_kpis_and_keep_branch_rows(self):
        result = calculate_analytics([], self.branches)

        self.assertEqual(result["total_revenue"], 0)
        self.assertEqual(result["cancelled_percent"], 0)
        self.assertEqual(result["average_booking_value"], 0)
        self.assertEqual(result["average_nights"], 0)
        self.assertEqual(result["status_counts"], {"completed": 0, "active": 0, "cancelled": 0})
        self.assertEqual(len(result["branches"]), 2)
        self.assertEqual(result["top_rooms"], [])


if __name__ == "__main__":
    unittest.main()
