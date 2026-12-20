"""FastAPI server: gives the Vue mobile app access to services/hotel_system.py.

Run from the project root:
    uvicorn api.main:app --reload --host 0.0.0.0

Every endpoint only converts HTTP input into arguments of a HotelSystem method and
the result back into JSON. Business rules stay in services/.
Interactive documentation: http://localhost:8000/docs
"""
import datetime
import io
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from models.entities import DEFAULT_BRANCH_ID
from services import gmaps, i18n, pricing
from services.hotel_system import HotelSystem
from services.payment import CARD_METHOD, HOTEL_METHOD, validate_card_details
from services.phone import (
    PHONE_COUNTRY_DETAILS, PHONE_COUNTRY_OPTIONS, combine_phone_number, validate_local_phone_number,
)
from services.receipt import generate_receipt_pdf, make_qr_image, qr_payload_for_reservation
from api.schemas import (
    GuestCheck, LoginData, ReservationCreate, ReservationUpdate, ReviewCreate, RoomCreate, RoomData,
    SupportTicketCreate, branch_to_json, quote_to_json, reservation_to_json, room_to_json,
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
# map tiles for the mobile map, from the same disk cache as the desktop map (data/map_tiles)
map_tiles = gmaps.GoogleMapsTileProvider()


@app.middleware("http")
async def use_client_language(request: Request, call_next):
    """Messages, pricing tags and receipts use the language and currency chosen in the app.
    services/i18n.py keeps them as module state (the desktop has one user), so they are set
    for every request: headers from api.js, query parameters for plain links (PDF receipt).
    Fine for the demo with one phone; two clients with different languages could mix them up."""
    lang = request.query_params.get("lang") or request.headers.get("x-lang") or "tr"
    currency = request.query_params.get("currency") or request.headers.get("x-currency") or "TRY"
    i18n.set_lang(lang if lang in i18n.TRANSLATIONS else "tr")
    i18n.set_currency(currency)
    return await call_next(request)


# services report wrong input with ValueError and a readable message -> 400 for the client,
# translated as the desktop does with i18n.translate(str(err))
@app.exception_handler(ValueError)
def service_error(request, error: ValueError):
    return JSONResponse(status_code=400, content={"detail": i18n.translate(str(error))})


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
        raise HTTPException(status_code=404, detail=i18n.translate("Reservation not found."))
    return reservation


def stay_quote(room, check_in, check_out) -> dict:
    """Price with the weekend and season rules, as the desktop room cards show it."""
    quote = quote_to_json(hotel.calculate_stay_price(room.price, check_in, check_out))
    quote["tags_text"] = pricing.format_pricing_tags(quote["tags"])
    return quote


# texts and currencies of services/i18n.py, so the app shows the same words as the desktop
@app.get("/i18n/{lang}")
def translations(lang: str):
    if lang not in i18n.TRANSLATIONS:
        raise HTTPException(status_code=404, detail=f"Language '{lang}' not found.")
    return {
        "keys": i18n.TRANSLATIONS[lang],
        "texts": i18n.TEXT_TRANSLATIONS[lang],
        "currencies": {
            code: {"symbol": symbol, "rate": rate, "decimals": decimals}
            for code, (symbol, rate, decimals) in i18n.CURRENCY_META.items()
        },
    }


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
        {"room": room_to_json(room), "free": free_count, "quote": stay_quote(room, check_in, check_out)}
        for room, free_count in hotel.get_room_types_with_availability(check_in, check_out, branch_id)
    ]


@app.get("/rooms/{number}")
def get_room(number: int):
    return room_to_json(find_room(number))


# booking dialog: country codes of the phone field and the check before the payment step
@app.get("/phone-countries")
def phone_countries():
    return [
        {"option": option, **PHONE_COUNTRY_DETAILS[option]}
        for option in PHONE_COUNTRY_OPTIONS
    ]


@app.post("/guests/check")
def check_guest(data: GuestCheck):
    # the same steps as submit_booking() of the desktop booking dialog
    if not data.guest_name.strip() or not data.guest_email.strip() or not data.local_phone.strip():
        raise ValueError(i18n.t("fill_contact_details"))
    if data.phone_country not in PHONE_COUNTRY_DETAILS:
        raise ValueError(i18n.t("invalid_phone"))
    phone_error = validate_local_phone_number(data.phone_country, data.local_phone)
    if phone_error:
        raise ValueError(phone_error)
    guest_phone = combine_phone_number(data.phone_country, data.local_phone)
    hotel.validate_guest_details(data.guest_name, data.guest_email, guest_phone)
    return {"guest_phone": guest_phone}


# reservations (customer side)
@app.post("/reservations", status_code=201)
def create_reservation(data: ReservationCreate):
    find_branch(data.branch_id)
    # PaymentDialog._confirm: the card is only checked, its details are not saved
    payment_method = payment_status = HOTEL_METHOD
    if data.payment_method == "card":
        card = data.card
        error = (
            validate_card_details(card.cardholder, card.number, card.expiry, card.cvv)
            if card else i18n.t("card_name_required")
        )
        if error:
            raise ValueError(error)
        payment_method, payment_status = CARD_METHOD, "Paid"

    reservation = hotel.create_reservation(
        find_room(data.room_id), data.guest_name, data.guest_email, data.guest_phone,
        data.check_in, data.check_out, data.guests_count, branch_id=data.branch_id,
        payment_method=payment_method, payment_status=payment_status,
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


# PDF / QR receipt (gui/receipt_dialog.py)
@app.get("/reservations/{reservation_id}/qr.png")
def reservation_qr(reservation_id: str):
    reservation = find_reservation(reservation_id)
    payload = qr_payload_for_reservation(reservation, hotel.get_branch(reservation.branch_id))
    buffer = io.BytesIO()
    make_qr_image(payload, box_size=6, border=3).save(buffer, format="PNG")
    return Response(buffer.getvalue(), media_type="image/png")


@app.get("/reservations/{reservation_id}/receipt.pdf")
def reservation_receipt(reservation_id: str):
    reservation = find_reservation(reservation_id)
    # generate_receipt_pdf() writes a file; it is read back and the temporary folder removed
    with tempfile.TemporaryDirectory() as folder:
        path = generate_receipt_pdf(
            reservation, Path(folder) / "receipt.pdf", branch=hotel.get_branch(reservation.branch_id)
        )
        content = path.read_bytes()
    filename = f"LoftHouse_{reservation.reservation_id}.pdf"
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# guest reviews and 24/7 support (Reviews & Support section)
@app.get("/reviews")
def reviews():
    average, count = hotel.average_rating()
    # the desktop page shows the three newest reviews before the sample stories
    return {"average": average, "count": count, "latest": hotel.load_reviews()[-3:]}


@app.post("/reviews", status_code=201)
def add_review(data: ReviewCreate):
    find_branch(data.branch_id)
    return hotel.add_review(data.guest_name, data.rating, data.comment, branch_id=data.branch_id)


@app.post("/support-tickets", status_code=201)
def add_support_ticket(data: SupportTicketCreate):
    branch = find_branch(data.branch_id)
    ticket = hotel.add_support_ticket(data.guest_name, data.contact, f"Support ({branch.city})", data.message)
    return {"id": ticket["id"]}


# Google Maps tiles for the Destinations map
@app.get("/map-tiles/{layer}/{z}/{x}/{y}.png")
def map_tile(layer: str, z: int, x: int, y: int):
    path = map_tiles.tile_file(layer, z, x, y)
    if path is None:
        raise HTTPException(status_code=404, detail="Map tile not available.")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "max-age=604800"})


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
