"""Facade of the service layer.

The FastAPI server (api/main.py), the desktop GUI and Jarvis talk only to HotelSystem.
It holds no business rules itself: every method passes the call to the service
responsible for it, so callers do not need to know how services/ is split up.
"""
from __future__ import annotations

import datetime

from models.entities import DEFAULT_BRANCH_ID
from services import authentication, pricing, validators
from services.initialization import create_services


class HotelSystem:
    def __init__(self, storage=None):
        services = create_services(storage)
        self.storage = services.storage
        self.rooms = services.rooms
        self.reservations = services.reservations
        self.availability = services.availability
        self.guests = services.guests
        self.reviews = services.reviews
        self.support = services.support
        self.analytics = services.analytics

    # ── Authentication & validation ──────────────────────────────────────────
    def check_login(self, username, password):
        return authentication.check_login(username, password)

    @staticmethod
    def validate_guest_details(full_name: str, email: str, phone: str):
        validators.validate_guest_details(full_name, email, phone)

    @staticmethod
    def validate_contact(email: str, phone: str):
        validators.validate_contact(email, phone)

    def data_version(self):
        # changes whenever rooms or reservations were saved, so screens know when to reload
        return self.storage.last_modified()

    # ── Rooms & branches ─────────────────────────────────────────────────────
    def load_rooms(self):
        return self.rooms.load_rooms()

    def get_room(self, number):
        return self.rooms.get_room(number)

    def save_rooms(self, rooms):
        self.rooms.save_rooms(rooms)

    def add_room(self, number, room_type, capacity, price):
        self.rooms.add_room(number, room_type, capacity, price)

    def update_room(self, number, room_type, capacity, price):
        self.rooms.update_room(number, room_type, capacity, price)

    def delete_room(self, number):
        self.rooms.delete_room(number)

    def load_branches(self):
        return self.rooms.load_branches()

    def get_branch(self, branch_id):
        return self.rooms.get_branch(branch_id)

    # ── Pricing & availability ───────────────────────────────────────────────
    def calculate_stay_price(self, base_price: float, checkin: datetime.date, checkout: datetime.date) -> dict:
        return pricing.calculate_stay_price(base_price, checkin, checkout)

    def is_room_available(
        self,
        room_id,
        checkin,
        checkout,
        ignore_reservation_id=None,
        preloaded_reservations=None,
        branch_id=DEFAULT_BRANCH_ID,
    ):
        return self.availability.is_room_available(
            room_id, checkin, checkout, ignore_reservation_id, preloaded_reservations, branch_id
        )

    def get_rooms_with_availability(self, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        return self.availability.get_rooms_with_availability(checkin, checkout, branch_id)

    def get_available_rooms(self, guests, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        return self.availability.get_available_rooms(guests, checkin, checkout, branch_id)

    def get_room_types_with_availability(self, checkin, checkout, branch_id=DEFAULT_BRANCH_ID):
        return self.availability.get_room_types_with_availability(checkin, checkout, branch_id)

    def daily_status(self, day):
        return self.availability.daily_status(day)

    def occupancy_grid(self, start_day: datetime.date, days: int = 14, branch_id: str | None = None):
        return self.availability.occupancy_grid(start_day, days, branch_id)

    # ── Reservations ─────────────────────────────────────────────────────────
    def load_reservations(self):
        return self.reservations.load_reservations()

    def get_reservation(self, reservation_id):
        return self.reservations.get_reservation(reservation_id)

    def search_reservations(self, query):
        return self.reservations.search_reservations(query)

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
        return self.reservations.create_reservation(
            room, guest_name, guest_email, guest_phone, checkin, checkout, guests_count,
            branch_id, payment_method, payment_status,
        )

    def update_reservation(self, reservation_id, guest_email, guest_phone, new_checkin, new_checkout):
        return self.reservations.update_reservation(
            reservation_id, guest_email, guest_phone, new_checkin, new_checkout
        )

    def cancel_reservation(self, reservation_id):
        self.reservations.cancel_reservation(reservation_id)

    def check_in_reservation(self, reservation_id: str):
        return self.reservations.check_in_reservation(reservation_id)

    def check_out_reservation(self, reservation_id: str):
        return self.reservations.check_out_reservation(reservation_id)

    # ── Guests ───────────────────────────────────────────────────────────────
    def guest_history(self) -> list[dict]:
        return self.guests.guest_history()

    # ── Reviews & support ────────────────────────────────────────────────────
    def load_reviews(self) -> list[dict]:
        return self.reviews.load_reviews()

    def add_review(self, guest_name: str, rating: int, comment: str, branch_id: str = DEFAULT_BRANCH_ID) -> dict:
        return self.reviews.add_review(guest_name, rating, comment, branch_id)

    def average_rating(self) -> tuple[float, int]:
        return self.reviews.average_rating()

    def load_support_tickets(self) -> list[dict]:
        return self.support.load_support_tickets()

    def add_support_ticket(self, guest_name: str, contact: str, subject: str, message: str) -> dict:
        return self.support.add_support_ticket(guest_name, contact, subject, message)

    def resolve_support_ticket(self, ticket_id: str):
        self.support.resolve_support_ticket(ticket_id)

    # ── Analytics ────────────────────────────────────────────────────────────
    def occupancy(self, day):
        return self.analytics.occupancy(day)

    def statistics(self):
        return self.analytics.statistics()
