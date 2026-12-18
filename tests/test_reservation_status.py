import datetime
import unittest
from unittest.mock import Mock

from models.entities import Reservation
from services.hotel_system import HotelSystem


def reservation_record(status, check_in, check_out, reservation_id="LH-STATUS"):
    return {
        "number": reservation_id,
        "guest": {
            "first_name": "Taylor",
            "last_name": "Guest",
            "email": "taylor@example.com",
            "phone": "+1 555 123 4567",
        },
        "room_number": 12,
        "room_type": "Double",
        "check_in": check_in.isoformat(),
        "check_out": check_out.isoformat(),
        "guest_count": 2,
        "price_per_night": 100,
        "total_price": 200,
        "status": status,
        "branch": "russia",
    }


class ReservationCompletionTests(unittest.TestCase):
    def test_expired_non_cancelled_reservations_become_completed(self):
        today = datetime.date.today()
        check_in = today - datetime.timedelta(days=3)
        check_out = today - datetime.timedelta(days=1)

        for status in ("active", "checked_in", "checked_out", "confirmed"):
            with self.subTest(status=status):
                reservation = Reservation.from_dict(
                    reservation_record(status, check_in, check_out)
                )
                self.assertEqual(reservation.status, "completed")

        cancelled = Reservation.from_dict(
            reservation_record("cancelled", check_in, check_out)
        )
        self.assertEqual(cancelled.status, "cancelled")

    def test_invalid_checkout_date_does_not_complete_reservation(self):
        record = reservation_record(
            "active",
            datetime.date.today() - datetime.timedelta(days=3),
            datetime.date.today() - datetime.timedelta(days=1),
        )
        record["check_out"] = "not-a-date"

        self.assertEqual(Reservation.from_dict(record).status, "active")

    def test_loading_persists_automatic_completion(self):
        today = datetime.date.today()
        expired = reservation_record(
            "active",
            today - datetime.timedelta(days=3),
            today - datetime.timedelta(days=1),
        )
        cancelled = reservation_record(
            "cancelled",
            today - datetime.timedelta(days=3),
            today - datetime.timedelta(days=1),
            reservation_id="LH-CANCELLED",
        )
        hotel = HotelSystem.__new__(HotelSystem)
        hotel.storage = Mock()
        hotel.storage.load_reservations.return_value = [expired, cancelled]

        reservations = hotel.load_reservations()

        self.assertEqual([reservation.status for reservation in reservations], ["completed", "cancelled"])
        saved = hotel.storage.save_reservations.call_args.args[0]
        self.assertEqual(saved[0]["status"], "completed")
        self.assertEqual(saved[1]["status"], "cancelled")

    def test_completed_and_cancelled_reservations_do_not_block_availability(self):
        today = datetime.date.today()
        check_in = today + datetime.timedelta(days=2)
        check_out = today + datetime.timedelta(days=5)
        hotel = HotelSystem.__new__(HotelSystem)
        hotel.storage = Mock()

        for status in ("completed", "cancelled"):
            with self.subTest(status=status):
                record = reservation_record(status, check_in, check_out)
                self.assertTrue(
                    hotel.is_room_available(
                        room_id=12,
                        checkin=check_in,
                        checkout=check_out,
                        preloaded_reservations=[Reservation.from_dict(record)],
                        branch_id="russia",
                    )
                )

        active = reservation_record("active", check_in, check_out)
        self.assertFalse(
            hotel.is_room_available(
                room_id=12,
                checkin=check_in,
                checkout=check_out,
                preloaded_reservations=[Reservation.from_dict(active)],
                branch_id="russia",
            )
        )

    def test_completed_reservation_is_not_cancelled_by_service(self):
        today = datetime.date.today()
        record = reservation_record(
            "completed",
            today + datetime.timedelta(days=1),
            today + datetime.timedelta(days=3),
        )
        hotel = HotelSystem.__new__(HotelSystem)
        hotel.storage = Mock()
        hotel.storage.load_reservations.return_value = [record]

        hotel.cancel_reservation("LH-STATUS")

        saved = hotel.storage.save_reservations.call_args.args[0]
        self.assertEqual(saved[0]["status"], "completed")

    def test_completed_revenue_is_counted_but_not_as_active_or_checked_out(self):
        today = datetime.date.today()
        check_in = today + datetime.timedelta(days=1)
        check_out = today + datetime.timedelta(days=3)
        reservations = [
            Reservation.from_dict(reservation_record("completed", check_in, check_out, "LH-DONE")),
            Reservation.from_dict(reservation_record("active", check_in, check_out, "LH-ACTIVE")),
            Reservation.from_dict(reservation_record("checked_in", check_in, check_out, "LH-IN")),
            Reservation.from_dict(reservation_record("checked_out", check_in, check_out, "LH-OUT")),
            Reservation.from_dict(reservation_record("cancelled", check_in, check_out, "LH-CANCEL")),
        ]
        hotel = HotelSystem.__new__(HotelSystem)
        hotel.load_reservations = Mock(return_value=reservations)
        hotel.average_rating = Mock(return_value=(4.5, 0))
        hotel.load_support_tickets = Mock(return_value=[])

        stats = hotel.statistics()

        self.assertEqual(stats["revenue"], 800)
        self.assertEqual(stats["active"], 2)
        self.assertEqual(stats["checked_in"], 1)
        self.assertEqual(stats["checked_out"], 1)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["cancelled"], 1)


if __name__ == "__main__":
    unittest.main()
