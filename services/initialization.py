"""Creates the services and connects them to each other.

The order matters: a service gets only the services it needs, created before it.
"""
from __future__ import annotations

from dataclasses import dataclass

from services.analytics import AnalyticsService
from services.availability import AvailabilityService
from services.guest_manager import GuestManager
from services.reservation_manager import ReservationManager
from services.reviews import ReviewService
from services.room_manager import RoomManager
from services.storage import Storage
from services.support import SupportService


@dataclass
class Services:
    storage: Storage
    rooms: RoomManager
    reservations: ReservationManager
    availability: AvailabilityService
    guests: GuestManager
    reviews: ReviewService
    support: SupportService
    analytics: AnalyticsService


def create_services(storage: Storage | None = None) -> Services:
    # tests pass a fake storage; the app uses the JSON files in data/
    if storage is None:
        storage = Storage()
    rooms = RoomManager(storage)
    reservations = ReservationManager(storage, rooms)
    availability = AvailabilityService(rooms, reservations)
    reviews = ReviewService(storage)
    support = SupportService(storage)
    return Services(
        storage=storage,
        rooms=rooms,
        reservations=reservations,
        availability=availability,
        guests=GuestManager(reservations),
        reviews=reviews,
        support=support,
        analytics=AnalyticsService(availability, reservations, reviews, support),
    )
