from __future__ import annotations

import datetime
import uuid

from models.entities import Guest, Reservation, DEFAULT_BRANCH_ID
from services import pricing
from services.availability import is_room_free
from services.validators import validate_contact, validate_guest_details


class ReservationManager:
    """Creating, finding and changing reservations, including check-in and check-out."""

    def __init__(self, storage, rooms):
        self.storage = storage
        self.rooms = rooms

    def _load_reservations_from_records(self, raw_reservations):
        reservations = []
        status_changed = False
        for raw in raw_reservations:
            reservation = Reservation.from_dict(raw)
            stored_status = str(raw.get("status") or "active").strip().lower()
            if reservation.status != stored_status:
                raw["status"] = reservation.status
                status_changed = True
            reservations.append(reservation)

        # Reservation.from_dict marks past stays as completed; save that so the file agrees
        if status_changed:
            self.storage.save_reservations(raw_reservations)
        return reservations

    def load_reservations(self):
        return self._load_reservations_from_records(self.storage.load_reservations())

    def get_reservation(self, reservation_id):
        for reservation in self.load_reservations():
            if reservation.reservation_id == reservation_id:
                return reservation
        return None

    def search_reservations(self, query):
        q = query.strip().lower()
        if not q:
            return []

        query_digits = "".join(ch for ch in q if ch.isdigit())
        reservations = self.load_reservations()
        matches = []

        for res_obj in reservations:
            res_code = str(res_obj.reservation_id).strip().lower()
            res_email = str(res_obj.guest.email).strip().lower()
            res_name = str(res_obj.guest.full_name).strip().lower()
            res_phone_digits = "".join(ch for ch in str(res_obj.guest.phone) if ch.isdigit())

            is_code_match = q == res_code
            is_email_match = bool(res_email) and q == res_email
            is_phone_match = len(query_digits) >= 6 and query_digits == res_phone_digits
            is_name_match = len(q) >= 3 and q in res_name

            if is_code_match or is_email_match or is_phone_match or is_name_match:
                matches.append(res_obj)

        return matches

    def create_reservation(
        self,
        room,
        guest_name,
        guest_email,
        guest_phone,
        checkin,
        checkout,
        guests_count,
        branch_id=DEFAULT_BRANCH_ID,
        payment_method="Pay at Hotel",
        payment_status="Pay at Hotel",
    ):
        today = datetime.date.today()
        if checkin < today:
            raise ValueError("Check-in date cannot be in the past.")
        if checkout <= checkin:
            raise ValueError("Check-out date must be after check-in date.")
        if guests_count < 1 or guests_count > room.capacity:
            raise ValueError(f"Room #{room.id} supports between 1 and {room.capacity} guests.")

        validate_guest_details(guest_name, guest_email, guest_phone)

        reservations = self.storage.load_reservations()
        loaded_reservations = self._load_reservations_from_records(reservations)
        if not is_room_free(room.id, checkin, checkout, loaded_reservations, branch_id=branch_id):
            raise ValueError(f"Room #{room.id} is already booked for the selected dates.")

        existing_ids = {reservation.reservation_id for reservation in loaded_reservations}
        reservation_id = f"LH-{uuid.uuid4().hex[:6].upper()}"
        while reservation_id in existing_ids:
            reservation_id = f"LH-{uuid.uuid4().hex[:6].upper()}"

        quote = pricing.calculate_stay_price(room.price, checkin, checkout)

        guest = Guest(
            full_name=" ".join(guest_name.strip().split()),
            email=guest_email.strip().lower(),
            phone=guest_phone.strip(),
        )
        new_reservation = Reservation(
            reservation_id=reservation_id,
            room_id=room.id,
            room_name=room.name,
            guest=guest,
            check_in=checkin.isoformat(),
            check_out=checkout.isoformat(),
            guests_count=guests_count,
            nights=quote["nights"],
            price_per_night=quote["avg_nightly"],
            total_price=quote["total"],
            status="active",
            branch_id=branch_id,
            payment_method=payment_method,
            payment_status=payment_status,
        )

        reservations.append(new_reservation.to_dict())
        self.storage.save_reservations(reservations)
        return new_reservation

    def update_reservation(self, reservation_id, guest_email, guest_phone, new_checkin, new_checkout):
        today = datetime.date.today()
        if new_checkin < today:
            raise ValueError("New check-in date cannot be in the past.")
        if new_checkout <= new_checkin:
            raise ValueError("Check-out date must be after check-in date.")

        validate_contact(guest_email, guest_phone)

        raw_reservations = self.storage.load_reservations()
        updated_reservations = []
        updated_obj = None

        for raw in raw_reservations:
            res_obj = Reservation.from_dict(raw)
            if res_obj.reservation_id == reservation_id:
                if res_obj.status not in ("active", "checked_in"):
                    raise ValueError(f"{res_obj.status.capitalize()} reservations cannot be modified.")
                if not is_room_free(
                    res_obj.room_id,
                    new_checkin,
                    new_checkout,
                    raw_reservations,
                    branch_id=res_obj.branch_id,
                    ignore_reservation_id=reservation_id,
                ):
                    raise ValueError(f"Room #{res_obj.room_id} is not available for the new dates.")

                room = self.rooms.get_room(res_obj.room_id)
                base_rate = room.price if room else res_obj.price_per_night
                quote = pricing.calculate_stay_price(base_rate, new_checkin, new_checkout)

                res_obj.guest.email = guest_email.strip().lower()
                res_obj.guest.phone = guest_phone.strip()
                res_obj.check_in = new_checkin.isoformat()
                res_obj.check_out = new_checkout.isoformat()
                res_obj.nights = quote["nights"]
                res_obj.price_per_night = quote["avg_nightly"]
                res_obj.total_price = quote["total"]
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
            if res_obj.reservation_id == reservation_id and res_obj.status == "active":
                res_obj.cancel()
            updated_reservations.append(res_obj.to_dict())

        self.storage.save_reservations(updated_reservations)

    def check_in_reservation(self, reservation_id: str) -> Reservation:
        raw_reservations = self.storage.load_reservations()
        updated = []
        target = None
        for raw in raw_reservations:
            res = Reservation.from_dict(raw)
            if res.reservation_id == reservation_id:
                if res.status != "active":
                    raise ValueError(f"Only active reservations can check in (current: {res.status}).")
                res.status = "checked_in"
                target = res
            updated.append(res.to_dict())
        if target is None:
            raise ValueError("Reservation not found.")
        self.storage.save_reservations(updated)
        return target

    def check_out_reservation(self, reservation_id: str) -> Reservation:
        raw_reservations = self.storage.load_reservations()
        updated = []
        target = None
        for raw in raw_reservations:
            res = Reservation.from_dict(raw)
            if res.reservation_id == reservation_id:
                if res.status not in ("active", "checked_in"):
                    raise ValueError(f"Cannot check out from status: {res.status}.")
                res.status = "checked_out"
                target = res
            updated.append(res.to_dict())
        if target is None:
            raise ValueError("Reservation not found.")
        self.storage.save_reservations(updated)
        return target
