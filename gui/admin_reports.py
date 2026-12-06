import customtkinter as ctk
from tkinter import messagebox
from . import theme
from .widgets import label, button, Form, Table
from datetime import date
from models.entities import ROOM_TYPES
from services.validators import parse_date

ROOM_COLUMNS = [("Room", 90), ("Type", 120), ("Capacity", 100), ("Price / night", 120)]

def room_row(room):
    return room.id, [room.id, room.name, room.capacity, f"${room.price:,.2f}"]

def button_row(parent, items):
    """items = [(text, action, kind)]"""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(anchor="w", pady=8)
    for text, action, kind in items:
        button(row, text, action, kind=kind).pack(side="left", padx=(0, 10))

def cards(parent, items, columns=3):
    """items = [(caption, value)] shown as boxes in a grid."""
    grid = ctk.CTkFrame(parent, fg_color="transparent")
    grid.pack(fill="x", pady=6)
    grid.grid_columnconfigure(tuple(range(columns)), weight=1, uniform="stat")
    for index, (caption, value) in enumerate(items):
        box = ctk.CTkFrame(grid, fg_color=theme.PANEL, corner_radius=0)
        box.grid(row=index // columns, column=index % columns, padx=6, pady=6, sticky="nsew")
        label(box, str(value), 28, theme.GOLD, serif=True).pack(pady=(18, 0))
        label(box, caption, 13, theme.MUTED).pack(pady=(0, 18))
    return grid

class DateReport(ctk.CTkFrame):
    """Base class for reports that depend on a selected date (inheritance)."""

    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(anchor="w")
        self.form = Form(row, [("day", "Date (YYYY-MM-DD)", "YYYY-MM-DD")])
        self.form.pack(side="left")
        self.form.set("day", date.today())
        button(row, "Show", command=self.refresh, width=100).pack(side="left", pady=6)
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        day = self.form.values()["day"]
        info = self.hotel.occupancy(day)  # raises an error before the screen is cleared
        # CTkFrame.winfo_children returns a list of the frame's direct child widgets
        for child in self.body.winfo_children():
            child.destroy()
        self.render(day, info)

    def render(self, day, info):
        pass


class Dashboard(ctk.CTkFrame):
    def __init__(self, master, hotel):
        super().__init__(master=master, fg_color=theme.BG)
        self.hotel = hotel
        self.body = ctk.CTkFrame(self, fg_color='transparent')
        self.body.pack(fill="both", expand=True)
        top_frame = ctk.CTkFrame(self.body, fg_color='transparent')
        top_frame.pack(side='top', expand=True, anchor='center')
        self.form = Form(top_frame, [("date", "Date (YYYY-MM-DD)", "YYYY-MM-DD")])
        self.form.set("date", str(date.today()))
        self.form.pack(expand=True, side='left', anchor='s')
        btn = button(top_frame, "Show", command=self.refresh, kind="gold")
        btn.pack(side='left', expand=True, anchor='s', pady=6)
        self.row = ctk.CTkFrame(self.body, fg_color='transparent')
        self.row.pack(fill='x')
        self.refresh()

    def refresh(self):
        day = self.form.values()['date']
        info = self.hotel.occupancy(day)

        for child in self.row.winfo_children():
            child.destroy()
        self.render(info)
        pass

    def render(self, info):
        stats = self.hotel.statistics()
        cards(self.row, [("Total rooms", info["total"]), ("Occupied rooms", info["occupied"]),
                            ("Free rooms", info["free"]), ("Occupancy rate", f"{info['rate']:g}%"),
                            ("Active reservations", stats["active"]), ("Total guests", stats["guests"]),
                            ("Total revenue", f"${stats['revenue']:,.2f}")], columns=4)

class Rooms(ctk.CTkFrame):
    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        self.table = Table(self, ROOM_COLUMNS, height=11)
        self.table.pack(fill="x")
        self.table.on_select(self.load_selected)
        self.form = Form(self, [("number", "Room number", "e.g. 105"),
                                ("room_type", "Room type", list(ROOM_TYPES)),
                                ("capacity", "Capacity", "e.g. 2"),
                                ("price", "Price per night ($)", "e.g. 95")], columns=4, width=180)
        self.form.pack(anchor="w", pady=10)
        button_row(self, [("Add room", self.add, "gold"), ("Update room", self.update_room, "gold"),
                          ("Delete room", self.delete, "danger")])
        label(self, "To update or delete, select a room in the table. The room number cannot be changed.",
              12, theme.MUTED).pack(anchor="w")
        self.refresh()

    def refresh(self):
        self.table.fill(map(room_row, self.hotel.load_rooms()))

    def load_selected(self):
        number = self.table.selected()
        if number:
            room = self.hotel.get_room(number)
            for key, value in room.to_dict().items():
                self.form.set(key, value)

    def add(self):
        self.hotel.add_room(**self.form.values())
        self.refresh()

    def update_room(self):
        self.hotel.update_room(**self.form.values())
        self.refresh()

    def delete(self):
        number = self.table.selected()
        if number and messagebox.askyesno("Delete room", f"Delete room {number}?"):
            self.hotel.delete_room(number)
            self.refresh()

class Reservations(ctk.CTkFrame):
    COLUMNS = [("Number", 100), ("Guest", 160), ("Room", 60), ("Check-in", 100),
               ("Check-out", 100), ("Guests", 60), ("Total", 90), ("Status", 90)]
    FIELDS = [("email", "Email", ""), ("phone", "Phone", ""),
              ("check_in", "Check-in", "YYYY-MM-DD"), ("check_out", "Check-out", "YYYY-MM-DD")]

    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        self.search = Form(self, [("query", "Search by number, guest, phone or room", "")], width=340)
        self.search.pack(anchor="w", pady=(0, 10))
        self.search.inputs["query"].bind("<KeyRelease>", lambda _event: self.refresh())
        self.table = Table(self, self.COLUMNS, height=9)
        self.table.pack(fill="x")
        self.table.on_select(self.load_selected)
        self.form = Form(self, self.FIELDS, columns=4, width=180)
        self.form.pack(anchor="w", pady=10)
        button_row(self, [("Save changes", self.save, "gold"),
                          ("Cancel reservation", self.cancel, "danger")])
        self.refresh()

    def refresh(self):
        query = self.search.values()["query"].strip().lower()
        rows = []
        for r in self.hotel.load_reservations():
            values = [r.reservation_id, r.guest.full_name, r.room_id, r.check_in, r.check_out,
                      r.guests_count, f"${r.total_price:,.2f}", r.status]
            # show a row if the search text appears in any of its cells
            if query in " ".join(map(str, values)).lower() + " " + r.guest.phone:
                rows.append((r.reservation_id, values))
        self.table.fill(rows)

    def load_selected(self):
        number = self.table.selected()
        if number:
            r = self.hotel.get_reservation(number)
            values = {"email": r.guest.email, "phone": r.guest.phone,
                      "check_in": r.check_in, "check_out": r.check_out}
            for key, value in values.items():
                self.form.set(key, value)

    def save(self):
        number = self.table.selected()
        if number:
            v = self.form.values()
            self.hotel.update_reservation(number, v["email"], v["phone"],
                                          parse_date(v["check_in"]), parse_date(v["check_out"]))
            self.refresh()

    def cancel(self):
        number = self.table.selected()
        if number and messagebox.askyesno("Cancel reservation", f"Cancel reservation {number}?"):
            self.hotel.cancel_reservation(number)
            self.refresh()
