from __future__ import annotations

import datetime
from datetime import date
from tkinter import messagebox
import customtkinter as ctk

from . import theme
from .widgets import label, button, Form, Table
from .receipt_dialog import show_receipt_dialog
from models.entities import ROOM_TYPES
from services import i18n
from services.validators import parse_date

ROOM_COLUMNS = [("Room", 90), ("Type", 120), ("Capacity", 100), ("Price / night", 130)]


def room_row(room):
    return room.id, [room.id, i18n.translate(room.name), room.capacity, i18n.format_price(room.price)]


def button_row(parent, items):
    """items = [(text, action, kind)]"""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(anchor="w", pady=8)
    for text, action, kind in items:
        button(row, text, action, kind=kind).pack(side="left", padx=(0, 10))


def cards(parent, items, columns=4):
    """items = [(caption, value)] shown as boxes in a grid."""
    grid = ctk.CTkFrame(parent, fg_color="transparent")
    grid.pack(fill="x", pady=6)
    grid.grid_columnconfigure(tuple(range(columns)), weight=1, uniform="stat")
    for index, (caption, value) in enumerate(items):
        box = ctk.CTkFrame(grid, fg_color=theme.PANEL, corner_radius=12)
        box.grid(row=index // columns, column=index % columns, padx=6, pady=6, sticky="nsew")
        label(box, str(value), 24, theme.GOLD, serif=True).pack(pady=(16, 2))
        label(box, caption, 12, theme.MUTED).pack(pady=(0, 16))
    return grid


class Dashboard(ctk.CTkFrame):
    def __init__(self, master, hotel):
        super().__init__(master=master, fg_color=theme.BG)
        self.hotel = hotel
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True)
        top_frame = ctk.CTkFrame(self.body, fg_color="transparent")
        top_frame.pack(side="top", expand=True, anchor="center")
        self.form = Form(top_frame, [("date", "Date (YYYY-MM-DD)", "YYYY-MM-DD")])
        self.form.set("date", str(date.today()))
        self.form.pack(expand=True, side="left", anchor="s")
        btn = button(top_frame, "Show", command=self.refresh, kind="gold")
        btn.pack(side="left", expand=True, anchor="s", pady=6)
        self.row = ctk.CTkFrame(self.body, fg_color="transparent")
        self.row.pack(fill="x")
        self.refresh()

    def refresh(self):
        day = self.form.values()["date"]
        info = self.hotel.occupancy(day)
        for child in self.row.winfo_children():
            child.destroy()
        self.render(info)

    def render(self, info):
        stats = self.hotel.statistics()
        cards(
            self.row,
            [
                ("Total Rooms", info["total"]),
                ("Occupied", info["occupied"]),
                ("Free Rooms", info["free"]),
                ("Occupancy Rate", f"{info['rate']:g}%"),
                (
                    "Active / Checked-In",
                    i18n.tf(
                        "active_checked_in_value",
                        active=stats["active"],
                        checked_in=stats["checked_in"],
                    ),
                ),
                ("Checked-Out", stats["checked_out"]),
                (i18n.t("completed"), stats["completed"]),
                ("Total Revenue", i18n.format_price(stats["revenue"])),
                (
                    "Rating / Tickets",
                    i18n.tf(
                        "rating_tickets_value",
                        rating=stats["avg_rating"],
                        tickets=stats["open_tickets"],
                    ),
                ),
            ],
            columns=3,
        )


class Rooms(ctk.CTkFrame):
    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        self.table = Table(self, ROOM_COLUMNS, height=11)
        self.table.pack(fill="x")
        self.table.on_select(self.load_selected)
        self.form = Form(
            self,
            [
                ("number", "Room number", "e.g. 105"),
                ("room_type", "Room type", list(ROOM_TYPES)),
                ("capacity", "Capacity", "e.g. 2"),
                ("price", "Base price ($)", "e.g. 95"),
            ],
            columns=4,
            width=180,
        )
        self.form.pack(anchor="w", pady=10)
        button_row(
            self,
            [
                ("Add room", self.add, "gold"),
                ("Update room", self.update_room, "gold"),
                ("Delete room", self.delete, "danger"),
            ],
        )
        label(
            self,
            "Select a room in the table to update or delete. Dynamic/seasonal rules apply automatically at booking.",
            12,
            theme.MUTED,
        ).pack(anchor="w")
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
        if number and messagebox.askyesno(
            i18n.t("delete_room"),
            i18n.tf("delete_room_confirmation", room_id=number),
        ):
            self.hotel.delete_room(number)
            self.refresh()


class Reservations(ctk.CTkFrame):
    COLUMNS = [
        ("Number", 100),
        ("Guest", 150),
        ("Branch", 95),
        ("Room", 55),
        ("Check-in", 95),
        ("Check-out", 95),
        ("Total", 95),
        ("Status", 95),
    ]
    FIELDS = [
        ("email", "Email", ""),
        ("phone", "Phone", ""),
        ("check_in", "Check-in", "YYYY-MM-DD"),
        ("check_out", "Check-out", "YYYY-MM-DD"),
    ]

    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        self.search = Form(self, [("query", "Search by number, guest, phone, branch or room", "")], width=360)
        self.search.pack(anchor="w", pady=(0, 10))
        self.search.inputs["query"].bind("<KeyRelease>", lambda _event: self.refresh())
        self.table = Table(self, self.COLUMNS, height=9)
        self.table.pack(fill="x")
        for status, color in theme.RESERVATION_STATUS_COLORS.items():
            self.table.tree.tag_configure(status, foreground=color)
        self.table.on_select(self.load_selected)
        self.form = Form(self, self.FIELDS, columns=4, width=180)
        self.form.pack(anchor="w", pady=10)
        button_row(
            self,
            [
                ("Save changes", self.save, "gold"),
                ("Check-In", self.check_in, "gold"),
                ("Check-Out", self.check_out, "ghost"),
                ("PDF / QR", self.open_receipt, "ghost"),
                ("Cancel", self.cancel, "danger"),
            ],
        )
        self.refresh()

    def refresh(self):
        query = self.search.values()["query"].strip().lower()
        rows = []
        statuses = {}
        for r in self.hotel.load_reservations():
            branch = self.hotel.get_branch(r.branch_id)
            city = branch.city if branch else r.branch_id
            values = [
                r.reservation_id,
                r.guest.full_name,
                city,
                r.room_id,
                r.check_in,
                r.check_out,
                i18n.format_price(r.total_price, branch),
                i18n.status_label(r.status),
            ]
            if query in " ".join(map(str, values)).lower() + " " + r.guest.phone:
                rows.append((r.reservation_id, values))
                statuses[r.reservation_id] = r.status
        self.table.fill(rows)
        for reservation_id, status in statuses.items():
            self.table.tree.item(str(reservation_id), tags=(status,))

    def load_selected(self):
        number = self.table.selected()
        if number:
            r = self.hotel.get_reservation(number)
            if r:
                for key, value in {
                    "email": r.guest.email,
                    "phone": r.guest.phone,
                    "check_in": r.check_in,
                    "check_out": r.check_out,
                }.items():
                    self.form.set(key, value)

    def save(self):
        number = self.table.selected()
        if not number:
            return
        try:
            v = self.form.values()
            self.hotel.update_reservation(
                number, v["email"], v["phone"], parse_date(v["check_in"]), parse_date(v["check_out"])
            )
            self.refresh()
        except ValueError as err:
            messagebox.showwarning(i18n.t("cannot_update"), i18n.translate(str(err)))

    def check_in(self):
        number = self.table.selected()
        if not number:
            return
        try:
            self.hotel.check_in_reservation(number)
            self.refresh()
        except ValueError as err:
            messagebox.showwarning(i18n.t("check_in_action"), i18n.translate(str(err)))

    def check_out(self):
        number = self.table.selected()
        if not number:
            return
        try:
            self.hotel.check_out_reservation(number)
            self.refresh()
        except ValueError as err:
            messagebox.showwarning(i18n.t("check_out_action"), i18n.translate(str(err)))

    def open_receipt(self):
        number = self.table.selected()
        if not number:
            return
        res = self.hotel.get_reservation(number)
        if res:
            show_receipt_dialog(self, res, branch=self.hotel.get_branch(res.branch_id))

    def cancel(self):
        number = self.table.selected()
        if number and messagebox.askyesno(
            i18n.t("cancel_reservation"),
            i18n.tf("cancel_admin_confirmation", reservation_id=number),
        ):
            self.hotel.cancel_reservation(number)
            self.refresh()


class CalendarView(ctk.CTkFrame):
    """14-Day Room × Date Occupancy Calendar Grid."""

    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        self.start_day = date.today()
        self.branches = hotel.load_branches()
        self.selected_branch = "ALL"

        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.pack(fill="x", pady=(0, 10))
        button(controls, "◀ -7 Days", lambda: self._shift(-7), kind="ghost", width=110).pack(side="left", padx=(0, 6))
        button(controls, "Today", self._go_today, kind="gold", width=90).pack(side="left", padx=(0, 6))
        button(controls, "+7 Days ▶", lambda: self._shift(7), kind="ghost", width=110).pack(side="left", padx=(0, 14))

        branch_names = ["All Branches"] + [b.city for b in self.branches]
        branch_names[0] = i18n.translate(branch_names[0])
        self.branch_menu = ctk.CTkOptionMenu(
            controls,
            values=branch_names,
            command=self._on_branch,
            fg_color=theme.PANEL,
            button_color=theme.GOLD,
            width=160,
        )
        self.branch_menu.pack(side="left")

        legend = ctk.CTkFrame(controls, fg_color="transparent")
        legend.pack(side="right")
        for col, txt in (("#2E6F40", "Free"), (theme.GOLD, "Active"), ("#3B82F6", "Checked-In")):
            ctk.CTkLabel(
                legend, text=f"■ {i18n.translate(txt)}", text_color=col, font=theme.body(11, "bold")
            ).pack(side="left", padx=6)

        self.grid_holder = ctk.CTkFrame(self, fg_color=theme.PANEL, corner_radius=12)
        self.grid_holder.pack(fill="both", expand=True)
        self.render()

    def _on_branch(self, city: str):
        if i18n.source_text(city) == "All Branches":
            self.selected_branch = "ALL"
        else:
            match = next((b.id for b in self.branches if b.city == city), "ALL")
            self.selected_branch = match
        self.render()

    def _shift(self, delta: int):
        self.start_day += datetime.timedelta(days=delta)
        self.render()

    def _go_today(self):
        self.start_day = date.today()
        self.render()

    def render(self):
        for w in self.grid_holder.winfo_children():
            w.destroy()

        bid = None if self.selected_branch == "ALL" else self.selected_branch
        dates, rows = self.hotel.occupancy_grid(self.start_day, days=14, branch_id=bid)

        ctk.CTkLabel(self.grid_holder, text=i18n.translate("Room"), font=theme.body(11, "bold"), text_color=theme.GOLD, width=78).grid(
            row=0, column=0, padx=4, pady=6
        )
        for ci, d in enumerate(dates, start=1):
            ctk.CTkLabel(
                self.grid_holder,
                text=f"{d.day:02d}\n{i18n.month_name(d.month, short=True)}",
                font=theme.body(10, "bold"),
                text_color=theme.GOLD if d.weekday() in (4, 5) else theme.MUTED,
                width=50,
            ).grid(row=0, column=ci, padx=2, pady=4)

        for ri, (room, cells) in enumerate(rows, start=1):
            ctk.CTkLabel(
                self.grid_holder,
                text=f"#{room.id} {i18n.translate(room.name)[:3]}",
                font=theme.body(11, "bold"),
                text_color=theme.WHITE,
                anchor="w",
            ).grid(row=ri, column=0, padx=6, pady=2, sticky="w")

            for ci, res in enumerate(cells, start=1):
                if res is None:
                    bg, fg, txt = "#243B2C", "#86EFAC", "·"
                elif res.status == "checked_in":
                    bg, fg, txt = "#1E3A8A", "#BFDBFE", res.guest.first_name[:4]
                else:
                    bg, fg, txt = theme.GOLD, theme.BG, res.guest.first_name[:4]
                cell = ctk.CTkLabel(
                    self.grid_holder,
                    text=txt,
                    fg_color=bg,
                    text_color=fg,
                    corner_radius=4,
                    width=48,
                    height=22,
                    font=theme.body(10, "bold"),
                )
                cell.grid(row=ri, column=ci, padx=1.5, pady=2)


class GuestsView(ctk.CTkFrame):
    """Guest History & CRM with VIP tier."""

    COLUMNS = [
        ("Guest", 180),
        ("Email", 200),
        ("Phone", 130),
        ("Stays", 65),
        ("Nights", 65),
        ("Total Spend", 110),
        ("Tier", 85),
    ]

    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        guests = hotel.guest_history()
        vips = sum(1 for g in guests if g["tier"] == "VIP")
        cards(
            self,
            [
                ("Unique Guests", len(guests)),
                ("VIP Guests (2+ stays / $500+)", vips),
                ("Total Stays", sum(g["stays"] for g in guests)),
            ],
            columns=3,
        )
        table = Table(self, self.COLUMNS, height=13)
        table.pack(fill="x", pady=(8, 0))
        rows = [
            (
                idx,
                [
                    g["name"],
                    g["email"],
                    g["phone"],
                    g["stays"],
                    g["total_nights"],
                    i18n.format_price(g["total_spend"]),
                    f"★ {g['tier']}" if g["tier"] == "VIP" else g["tier"],
                ],
            )
            for idx, g in enumerate(guests, start=1)
        ]
        table.fill(rows)


class FeedbackView(ctk.CTkFrame):
    """Guest Reviews + 24/7 Customer Support Tickets."""

    def __init__(self, parent, hotel):
        super().__init__(parent, fg_color="transparent")
        self.hotel = hotel
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        for w in self.body.winfo_children():
            w.destroy()

        avg, cnt = self.hotel.average_rating()
        tickets = self.hotel.load_support_tickets()
        open_t = sum(1 for tk in tickets if tk.get("status") != "resolved")
        cards(
            self.body,
            [
                ("Average Rating", f"{avg:.1f} ★" if cnt else "—"),
                ("Total Reviews", cnt),
                ("Open Support Tickets", open_t),
            ],
            columns=3,
        )

        # Support tickets
        label(self.body, "24/7 Support Tickets", 18, theme.GOLD, serif=True).pack(anchor="w", pady=(14, 6))
        if not tickets:
            label(self.body, "No support tickets submitted yet.", 13, theme.MUTED).pack(anchor="w", pady=4)
        for tk in reversed(tickets):
            box = ctk.CTkFrame(self.body, fg_color=theme.PANEL, corner_radius=12)
            box.pack(fill="x", pady=4)
            left = ctk.CTkFrame(box, fg_color="transparent")
            left.pack(side="left", fill="x", expand=True, padx=14, pady=10)
            status_value = tk.get("status", "open")
            status = status_value.upper()
            status_label = i18n.status_label(status_value)
            label(
                left,
                f"{tk.get('id')} · {tk.get('subject')} ({status_label})",
                13,
                theme.GOLD if status == "OPEN" else "#86EFAC",
                weight="bold",
            ).pack(anchor="w")
            label(left, f"{tk.get('guest_name')} ({tk.get('contact')}) · {tk.get('created_at')}", 11, theme.MUTED).pack(
                anchor="w"
            )
            label(left, tk.get("message", ""), 12, theme.WHITE, wraplength=640, justify="left").pack(anchor="w", pady=(4, 0))
            if tk.get("status") != "resolved":
                button(
                    box,
                    "Mark Resolved",
                    command=lambda tid=tk["id"]: self._resolve(tid),
                    kind="gold",
                    width=130,
                    height=34,
                ).pack(side="right", padx=14)

        # Reviews
        label(self.body, "Guest Reviews", 18, theme.GOLD, serif=True).pack(anchor="w", pady=(18, 6))
        reviews = self.hotel.load_reviews()
        if not reviews:
            label(self.body, "No guest reviews submitted yet.", 13, theme.MUTED).pack(anchor="w", pady=4)
        for rv in reversed(reviews):
            box = ctk.CTkFrame(self.body, fg_color=theme.PANEL, corner_radius=12)
            box.pack(fill="x", pady=4)
            stars = "★" * int(rv.get("rating", 5)) + "☆" * (5 - int(rv.get("rating", 5)))
            label(
                box,
                f"{stars}   {rv.get('guest_name')}  ·  {rv.get('created_at')}",
                13,
                theme.GOLD,
                weight="bold",
            ).pack(anchor="w", padx=14, pady=(10, 2))
            label(box, rv.get("comment", ""), 12, theme.WHITE, wraplength=740, justify="left").pack(
                anchor="w", padx=14, pady=(0, 10)
            )

    def _resolve(self, tid: str):
        self.hotel.resolve_support_ticket(tid)
        self.refresh()
