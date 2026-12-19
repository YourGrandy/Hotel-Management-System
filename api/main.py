"""FastAPI server: gives the Vue mobile app access to services/hotel_system.py.

Run from the project root:
    uvicorn api.main:app --reload --host 0.0.0.0

Every endpoint only converts HTTP input into arguments of a HotelSystem method and
the result back into JSON. Business rules stay in services/.
Interactive documentation: http://localhost:8000/docs
"""
import datetime

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from models.entities import DEFAULT_BRANCH_ID
from services.hotel_system import HotelSystem
from api.schemas import (
    LoginData, ReservationCreate, ReservationUpdate, RoomCreate, RoomData,
    branch_to_json, reservation_to_json, room_to_json,
)

app = FastAPI(title="LoftHouse API")

# the Vue app is served from another address (Vite dev server, phone, Capacitor),
# so the browser needs CORS headers to let it call this server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# one shared service object; the desktop window (root) is not needed here.
# Storage reads the JSON files on every call, so the desktop app and the API see the same data.
hotel = HotelSystem(root=None)


# services report wrong input with ValueError and a readable message -> 400 for the client
@app.exception_handler(ValueError)
def service_error(request, error: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(error)})


def find_branch(branch_id: str):
    # get_branch() falls back to the first hotel, so an unknown id is checked here
    for branch in hotel.load_branches():
        if branch.id == branch_id:
            return branch
    raise HTTPException(status_code=404, detail=f"Hotel '{branch_id}' not found.")


def find_room(number):
    room = hotel.get_room(number)
    if room is None:
        raise HTTPException(status_code=404, detail=f"Room #{number} not found.")
    return room


def find_reservation(reservation_id: str):
    reservation = hotel.get_reservation(reservation_id)
    if reservation is None:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    return reservation


# branches
@app.get("/branches")
def list_branches():
    return [branch_to_json(branch) for branch in hotel.load_branches()]


@app.get("/branches/{branch_id}")
def get_branch(branch_id: str):
    return branch_to_json(find_branch(branch_id))


# rooms and availability (dates come as YYYY-MM-DD query parameters)
@app.get("/rooms")
def list_rooms():
    return [room_to_json(room) for room in hotel.load_rooms()]


@app.get("/rooms/availability")
def rooms_with_availability(check_in: datetime.date, check_out: datetime.date,
                            branch_id: str = DEFAULT_BRANCH_ID):
    find_branch(branch_id)
    return [
        {"room": room_to_json(room), "available": available}
        for room, available in hotel.get_rooms_with_availability(check_in, check_out, branch_id)
    ]


@app.get("/rooms/available")
def available_rooms(guests: int, check_in: datetime.date, check_out: datetime.date,
                    branch_id: str = DEFAULT_BRANCH_ID):
    find_branch(branch_id)
    return [room_to_json(room) for room in hotel.get_available_rooms(guests, check_in, check_out, branch_id)]


@app.get("/rooms/types")
def room_types(check_in: datetime.date, check_out: datetime.date, branch_id: str = DEFAULT_BRANCH_ID):
    find_branch(branch_id)
    return [
        {"room": room_to_json(room), "free": free_count}
        for room, free_count in hotel.get_room_types_with_availability(check_in, check_out, branch_id)
    ]


@app.get("/rooms/{number}")
def get_room(number: int):
    return room_to_json(find_room(number))


# reservations (customer side)
@app.post("/reservations", status_code=201)
def create_reservation(data: ReservationCreate):
    find_branch(data.branch_id)
    reservation = hotel.create_reservation(
        find_room(data.room_id), data.guest_name, data.guest_email, data.guest_phone,
        data.check_in, data.check_out, data.guests_count, branch_id=data.branch_id,
    )
    return reservation_to_json(reservation)


@app.get("/reservations/search")
def search_reservations(query: str):
    return [reservation_to_json(reservation) for reservation in hotel.search_reservations(query)]


@app.get("/reservations/{reservation_id}")
def get_reservation(reservation_id: str):
    return reservation_to_json(find_reservation(reservation_id))


@app.put("/reservations/{reservation_id}")
def update_reservation(reservation_id: str, data: ReservationUpdate):
    reservation = hotel.update_reservation(
        reservation_id, data.guest_email, data.guest_phone, data.check_in, data.check_out,
    )
    return reservation_to_json(reservation)


@app.post("/reservations/{reservation_id}/cancel")
def cancel_reservation(reservation_id: str):
    # cancel_reservation() returns nothing, so the updated reservation is read back for the client
    find_reservation(reservation_id)
    hotel.cancel_reservation(reservation_id)
    return reservation_to_json(find_reservation(reservation_id))


# admin: the same login as the desktop panel (HotelSystem.check_login),
# sent with every request as HTTP Basic credentials
security = HTTPBasic()


def require_admin(credentials: HTTPBasicCredentials = Depends(security)):
    if not hotel.check_login(credentials.username, credentials.password):
        raise HTTPException(status_code=401, detail="Wrong username or password.")


@app.post("/admin/login")
def admin_login(data: LoginData):
    return {"ok": hotel.check_login(data.username, data.password)}


admin = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


@admin.get("/reservations")
def all_reservations():
    return [reservation_to_json(reservation) for reservation in hotel.load_reservations()]


@admin.post("/rooms", status_code=201)
def add_room(data: RoomCreate):
    if hotel.get_room(data.number) is not None:
        raise HTTPException(status_code=400, detail=f"Room #{data.number} already exists.")
    hotel.add_room(data.number, data.room_type, data.capacity, data.price)
    return room_to_json(find_room(data.number))


@admin.put("/rooms/{number}")
def update_room(number: int, data: RoomData):
    find_room(number)
    hotel.update_room(number, data.room_type, data.capacity, data.price)
    return room_to_json(find_room(number))


@admin.delete("/rooms/{number}", status_code=204)
def delete_room(number: int):
    find_room(number)
    hotel.delete_room(number)


@admin.get("/daily-status")
def daily_status(day: datetime.date):
    return [
        {"room": room_to_json(room), "reservation": reservation_to_json(res) if res else None}
        for room, res in hotel.daily_status(day)
    ]


@admin.get("/occupancy")
def occupancy(day: datetime.date):
    return hotel.occupancy(day)


@admin.get("/statistics")
def statistics():
    return hotel.statistics()


app.include_router(admin)
