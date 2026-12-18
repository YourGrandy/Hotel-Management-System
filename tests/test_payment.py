import datetime
import unittest
from unittest.mock import Mock

from gui.payment import validate_card_details
from models.entities import Reservation, Room
from services import i18n
from services.hotel_system import HotelSystem


class PaymentValidationTests(unittest.TestCase):
    def setUp(self):
        self.original_language = i18n.get_lang()
        i18n.set_lang("en")
        self.today = datetime.date(2030, 5, 15)

    def tearDown(self):
        i18n.set_lang(self.original_language)

    def test_accepts_valid_card_details_with_spaced_number(self):
        error = validate_card_details(
            "Taylor Guest",
            "4242 4242 4242 4242",
            "06/30",
            "123",
            today=self.today,
        )
        self.assertIsNone(error)

    def test_rejects_invalid_card_number_expiry_and_cvv(self):
        self.assertEqual(
            validate_card_details("Taylor Guest", "1234", "06/30", "123", self.today),
            i18n.t("card_number_invalid"),
        )
        self.assertEqual(
            validate_card_details("Taylor Guest", "4242424242424242", "13/30", "123", self.today),
            i18n.t("card_expiry_invalid"),
        )
        self.assertEqual(
            validate_card_details("Taylor Guest", "4242424242424242", "04/30", "123", self.today),
            i18n.t("card_expired"),
        )
        self.assertEqual(
            validate_card_details("Taylor Guest", "4242424242424242", "06/30", "12", self.today),
            i18n.t("card_cvv_invalid"),
        )

    def test_requires_cardholder_name(self):
        self.assertEqual(
            validate_card_details("", "4242424242424242", "06/30", "123", self.today),
            i18n.t("card_name_required"),
        )


class ReservationPaymentTests(unittest.TestCase):
    def _hotel_with_available_room(self):
        hotel = HotelSystem.__new__(HotelSystem)
        hotel.storage = Mock()
        hotel.storage.load_reservations.return_value = []
        hotel.is_room_available = Mock(return_value=True)
        return hotel

    def test_create_reservation_persists_only_payment_metadata(self):
        hotel = self._hotel_with_available_room()
        room = Room(12, "Double", 120, 2)
        checkin = datetime.date.today() + datetime.timedelta(days=10)
        checkout = checkin + datetime.timedelta(days=2)

        reservation = hotel.create_reservation(
            room=room,
            guest_name="Taylor Guest",
            guest_email="taylor@example.com",
            guest_phone="+1 555 123 4567",
            checkin=checkin,
            checkout=checkout,
            guests_count=2,
            branch_id="istanbul",
            payment_method="Credit/Debit Card",
            payment_status="Paid",
        )

        saved = hotel.storage.save_reservations.call_args.args[0][0]
        self.assertEqual(saved["payment_method"], "Credit/Debit Card")
        self.assertEqual(saved["payment_status"], "Paid")
        self.assertFalse(
            {"card_number", "cardholder_name", "expiry", "cvv"}.intersection(saved)
        )
        restored = Reservation.from_dict(saved)
        self.assertEqual(restored.payment_method, "Credit/Debit Card")
        self.assertEqual(restored.payment_status, "Paid")
        self.assertEqual(reservation.reservation_id, restored.reservation_id)

    def test_legacy_reservation_defaults_to_pay_at_hotel(self):
        reservation = Reservation.from_dict({
            "number": "LH-LEGACY",
            "guest": {
                "first_name": "Taylor",
                "last_name": "Guest",
                "email": "taylor@example.com",
                "phone": "+1 555 123 4567",
            },
            "room_number": 12,
            "check_in": "2030-06-01",
            "check_out": "2030-06-03",
            "guest_count": 2,
        })

        self.assertEqual(reservation.payment_method, "Pay at Hotel")
        self.assertEqual(reservation.payment_status, "Pay at Hotel")


if __name__ == "__main__":
    unittest.main()
