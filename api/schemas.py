"""Shapes of the data the API receives and sends.

Request bodies are Pydantic models, so FastAPI checks types and turns "2026-12-20"
into a date before a service method is called. Responses are plain dicts built from
the existing model objects (models/entities.py), so the models stay unchanged.
"""
import datetime

from pydantic import BaseModel


# request bodies
class ReservationCreate(BaseModel):
    room_id: int
    guest_name: str
    guest_email: str
    guest_phone: str
    check_in: datetime.date
    check_out: datetime.date
    guests_count: int
    branch_id: str


class ReservationUpdate(BaseModel):
    guest_email: str
    guest_phone: str
    check_in: datetime.date
    check_out: datetime.date


class RoomData(BaseModel):
    room_type: str
    capacity: int
    price: float


class RoomCreate(RoomData):
    number: int


class LoginData(BaseModel):
    username: str
    password: str


# responses: model objects -> JSON-friendly dicts
def branch_to_json(branch) -> dict:
    return {
        "id": branch.id,
        "country": branch.country,
        "city": branch.city,
        "address": branch.address,
        "phone": branch.phone,
        "currency": branch.currency,
        "symbol": branch.symbol,
        "rate": branch.rate,
        "decimals": branch.decimals,
        "latitude": branch.latitude,
        "longitude": branch.longitude,
    }


def room_to_json(room) -> dict:
    return {
        "id": room.id,
        "name": room.name,
        "price": room.price,
        "capacity": room.capacity,
        "description": room.description,
    }


def reservation_to_json(reservation) -> dict:
    guest = reservation.guest
    return {
        "reservation_id": reservation.reservation_id,
        "branch_id": reservation.branch_id,
        "room_id": reservation.room_id,
        "room_name": reservation.room_name,
        "guest": {
            "full_name": guest.full_name,
            "first_name": guest.first_name,
            "last_name": guest.last_name,
            "email": guest.email,
            "phone": guest.phone,
        },
        "check_in": reservation.check_in,
        "check_out": reservation.check_out,
        "guests_count": reservation.guests_count,
        "nights": reservation.nights,
        "price_per_night": reservation.price_per_night,
        "total_price": reservation.total_price,
        "status": reservation.status,
    }
