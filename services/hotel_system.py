
import datetime
import re
import uuid
from models.entities import Room, Guest, Reservation
from services.storage import Storage
from gui.admin import MyAdminPage
from gui.admin_login import AdminLogin
from gui.customer import CustomerPanel
from gui.welcome import WelcomeScreen

ADMIN_USERNAME = "Arsenii"
ADMIN_PASSWORD_HASH = "67"
PAGES = {"customer": CustomerPanel, "login": AdminLogin, "admin": MyAdminPage, "welcome": WelcomeScreen}

# to check if email pattern is good
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class HotelSystem:
    def __init__(self, root):
        self.storage = Storage()
        self.isAdmin = False
        self.page = None
        self.root = root

    def check_login(self, username, password):
        return username.strip() == ADMIN_USERNAME and password.strip() == ADMIN_PASSWORD_HASH

    # validating info
    @staticmethod
    def validate_guest_details(full_name: str, email: str, phone: str):
        clean_name = " ".join(full_name.strip().split())
        if sum(ch.isalpha() for ch in clean_name) < 2:
            raise ValueError("Please enter a valid full name (at least 2 letters).")

        HotelSystem.validate_contact(email, phone)

    @staticmethod
    def validate_contact(email: str, phone: str):
        clean_email = email.strip().lower()
        clean_phone = phone.strip()

        if not EMAIL_PATTERN.match(clean_email):
            raise ValueError("Please enter a valid email address (e.g. name@example.com).")

        digits = [ch for ch in clean_phone if ch.isdigit()]
        if len(digits) < 6 or not re.match(r"^[0-9+\-\s()]+$", clean_phone):
            raise ValueError("Please enter a valid phone number (at least 6 digits).")

    # rooms and availability
    def load_rooms(self):
        raw_rooms = self.storage.load_rooms()
        return [
            Room.from_dict(raw, fallback_id=idx)
            for idx, raw in enumerate(raw_rooms, start=1)
        ]

    def is_room_available(
        self,
        room_id,
        checkin,
        checkout,
        ignore_reservation_id=None,
        preloaded_reservations=None
    ):
        raw_reservations = (
            preloaded_reservations
            if preloaded_reservations is not None
            else self.storage.load_reservations()
        )
        for raw in raw_reservations:
            res = Reservation.from_dict(raw)
            if ignore_reservation_id and res.reservation_id == ignore_reservation_id:
                continue
            if res.status == "cancelled":
                continue
            if str(res.room_id) != str(room_id):
                continue

            try:
                res_in = datetime.date.fromisoformat(str(res.check_in)[:10])
                res_out = datetime.date.fromisoformat(str(res.check_out)[:10])
                if res_in < checkout and res_out > checkin:
                    return False
            except ValueError:
                continue
        return True

    def get_rooms_with_availability(self, checkin, checkout):
        rooms = self.load_rooms()
        raw_reservations = self.storage.load_reservations()
        return [
            (
                room,
                self.is_room_available(
                    room.id,
                    checkin,
                    checkout,
                    preloaded_reservations=raw_reservations
                )
            )
            for room in rooms
        ]

    def get_available_rooms(self, guests, checkin, checkout):
        return [
            room
            for room, available in self.get_rooms_with_availability(checkin, checkout)
            if room.capacity >= guests and available
        ]

    #reservation managment
    def create_reservation(self, room, guest_name, guest_email, guest_phone, checkin, checkout, guests_count):
        today = datetime.date.today()
        if checkin < today:
            raise ValueError("Check-in date cannot be in the past.")
        if checkout <= checkin:
            raise ValueError("Check-out date must be after check-in date.")
        if guests_count < 1 or guests_count > room.capacity:
            raise ValueError(f"Room #{room.id} supports between 1 and {room.capacity} guests.")

        self.validate_guest_details(guest_name, guest_email, guest_phone)

        reservations = self.storage.load_reservations()
        if not self.is_room_available(room.id, checkin, checkout, preloaded_reservations=reservations):
            raise ValueError(f"Room #{room.id} is already booked for the selected dates.")

        existing_ids = {
            Reservation.from_dict(raw).reservation_id for raw in reservations
        }
        reservation_id = f"LH-{uuid.uuid4().hex[:6].upper()}"
        while reservation_id in existing_ids:
            reservation_id = f"LH-{uuid.uuid4().hex[:6].upper()}"

        nights = max(1, (checkout - checkin).days)
        total_price = round(room.price * nights, 2)

        guest = Guest(
            full_name=" ".join(guest_name.strip().split()),
            email=guest_email.strip().lower(),
            phone=guest_phone.strip()
        )
        new_reservation = Reservation(
            reservation_id=reservation_id,
            room_id=room.id,
            room_name=room.name,
            guest=guest,
            check_in=checkin.isoformat(),
            check_out=checkout.isoformat(),
            guests_count=guests_count,
            nights=nights,
            price_per_night=room.price,
            total_price=total_price,
            status="active"
        )

        reservations.append(new_reservation.to_dict())
        self.storage.save_reservations(reservations)
        return new_reservation

    def search_reservations(self, query):
        q = query.strip().lower()
        if not q:
            return []

        query_digits = "".join(ch for ch in q if ch.isdigit())
        raw_reservations = self.storage.load_reservations()
        matches = []

        for raw in raw_reservations:
            res_obj = Reservation.from_dict(raw)
            res_code = str(res_obj.reservation_id).strip().lower()
            res_email = str(res_obj.guest.email).strip().lower()
            res_phone_digits = "".join(ch for ch in str(res_obj.guest.phone) if ch.isdigit())

            is_code_match = q == res_code
            is_email_match = bool(res_email) and q == res_email
            is_phone_match = len(query_digits) >= 6 and query_digits == res_phone_digits

            if is_code_match or is_email_match or is_phone_match:
                matches.append(res_obj)

        return matches

    def update_reservation(self, reservation_id, guest_email, guest_phone, new_checkin, new_checkout):
        today = datetime.date.today()
        if new_checkin < today:
            raise ValueError("New check-in date cannot be in the past.")
        if new_checkout <= new_checkin:
            raise ValueError("Check-out date must be after check-in date.")

        self.validate_contact(guest_email, guest_phone)

        raw_reservations = self.storage.load_reservations()
        updated_reservations = []
        updated_obj = None

        for raw in raw_reservations:
            res_obj = Reservation.from_dict(raw)
            if res_obj.reservation_id == reservation_id:
                if res_obj.status == "cancelled":
                    raise ValueError("Cancelled reservations cannot be modified.")
                if not self.is_room_available(
                    res_obj.room_id,
                    new_checkin,
                    new_checkout,
                    ignore_reservation_id=reservation_id,
                    preloaded_reservations=raw_reservations
                ):
                    raise ValueError(f"Room #{res_obj.room_id} is not available for the new dates.")

                nights = max(1, (new_checkout - new_checkin).days)
                res_obj.guest.email = guest_email.strip().lower()
                res_obj.guest.phone = guest_phone.strip()
                res_obj.check_in = new_checkin.isoformat()
                res_obj.check_out = new_checkout.isoformat()
                res_obj.nights = nights
                res_obj.total_price = round(res_obj.price_per_night * nights, 2)
                updated_obj = res_obj

            updated_reservations.append(res_obj.to_dict())

        if updated_obj is None:
            raise ValueError("Reservation not found.")

        self.storage.save_reservations(updated_reservations)
        return updated_obj

    def cancel_reservation(self, reservation_id):
        raw_reservations = self.storage.load_reservations()
        updated_reservations = []

        for raw in raw_reservations:
            res_obj = Reservation.from_dict(raw)
            if res_obj.reservation_id == reservation_id:
                res_obj.cancel()
            updated_reservations.append(res_obj.to_dict())

        self.storage.save_reservations(updated_reservations)

    def show(self, name, **options):
            if name == 'admin' and not self.isAdmin:
                name = 'login'
            old = self.page
            self.page = PAGES[name](self.root, self,  **options)
            if old:
                old.pack_forget()
                self.root.after(50, old.destroy)
            self.page.pack(fill="both", expand=True)