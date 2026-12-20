from __future__ import annotations

import datetime
from datetime import date
from tkinter import messagebox
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from . import theme
from .number_input import bind_number_input, format_phone
from .widgets import label, button, Form, Table
from .receipt_dialog import show_receipt_dialog
from models.entities import ROOM_TYPES
from services import i18n
from services.validators import parse_date

ROOM_COLUMNS = [("Room", 90), ("Type", 120), ("Capacity", 100), ("Price / night", 130)]


def room_row(room):
    return room.id, [room.id, i18n.translate(room.name), room.capacity, i18n.format_price(room.price)]


def button_row(parent, items):
    """items = [(text, action, kind, optional button options)]"""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(anchor="w", pady=8)
    for item in items:
        text, action, kind, *options = item
        button_options = options[0] if options else {}
        button(row, text, action, kind=kind, **button_options).pack(side="left", padx=(0, 10))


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
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.pack(fill="x", pady=(0, 2))
        self.form = Form(
            controls,
            [("date", i18n.t("date"), "YYYY-MM-DD")],
            columns=1,
            width=175,
        )
        self.displayed_day = str(date.today())
        self.form.set("date", self.displayed_day)
        self.form.pack(side="left")
        button(
            controls,
            i18n.t("show"),
            command=self.refresh,
            kind="gold",
            width=96,
            height=32,
        ).pack(side="left", padx=(0, 6), pady=(17, 0))

        self.cards_holder = ctk.CTkFrame(self, fg_color="transparent")
        self.cards_holder.pack(fill="x")
        self.chart_row = ctk.CTkFrame(self, fg_color="transparent")
        self.chart_row.pack(fill="both", expand=True, pady=(4, 0))
        self.chart_row.grid_columnconfigure((0, 1), weight=1, uniform="dashboard_chart")
        self.chart_row.grid_rowconfigure(0, weight=1)
        self.refresh()

    def refresh(self):
        day = self.form.values()["date"]
        info = self.hotel.occupancy(day)
        daily_status = self.hotel.daily_status(day)
        stats = self.hotel.statistics()
        self.displayed_day = day
        for child in self.cards_holder.winfo_children():
            child.destroy()
        for child in self.chart_row.winfo_children():
            child.destroy()
        self._render_cards(info, stats)
        self._render_charts(info, daily_status)

    def _render_cards(self, info, stats):
        items = [
            (i18n.t("total_rooms"), info["total"]),
            (i18n.t("occupied"), info["occupied"]),
            (i18n.t("free_rooms"), info["free"]),
            (i18n.t("occupancy_rate"), f"{info['rate']:g}%"),
            (
                i18n.t("active_checked_in"),
                i18n.tf(
                    "active_checked_in_value",
                    active=stats["active"],
                    checked_in=stats["checked_in"],
                ),
            ),
            (i18n.t("checked_out"), stats["checked_out"]),
            (i18n.t("completed"), stats["completed"]),
            (i18n.t("total_revenue"), i18n.format_price(stats["revenue"])),
            (
                i18n.t("rating_tickets"),
                i18n.tf(
                    "rating_tickets_value",
                    rating=stats["avg_rating"],
                    tickets=stats["open_tickets"],
                ),
            ),
        ]
        for row_index, row_items in enumerate((items[:5], items[5:])):
            row = ctk.CTkFrame(self.cards_holder, fg_color="transparent")
            row.pack(fill="x", pady=(0, 2))
            for column in range(len(row_items)):
                row.grid_columnconfigure(column, weight=1, uniform=f"dashboard_stats_{row_index}")
            for column, (caption, value) in enumerate(row_items):
                box = ctk.CTkFrame(row, fg_color=theme.PANEL, corner_radius=12, height=70)
                box.grid(row=0, column=column, padx=4, pady=3, sticky="nsew")
                box.grid_propagate(False)
                label(box, str(value), 18, theme.GOLD, weight="bold").pack(pady=(8, 1))
                label(
                    box,
                    caption,
                    10,
                    theme.MUTED,
                    wraplength=155,
                ).pack(pady=(0, 7))

    def _render_charts(self, info, daily_status):
        occupancy_box = ctk.CTkFrame(self.chart_row, fg_color=theme.PANEL, corner_radius=12)
        occupancy_box.grid(row=0, column=0, padx=(0, 5), sticky="nsew")
        reservations_box = ctk.CTkFrame(self.chart_row, fg_color=theme.PANEL, corner_radius=12)
        reservations_box.grid(row=0, column=1, padx=(5, 0), sticky="nsew")

        label(
            occupancy_box,
            i18n.t("dashboard_room_occupancy"),
            theme.TEXT_LEAD,
            theme.GOLD,
            serif=True,
        ).pack(anchor="w", padx=14, pady=(10, 0))
        self._render_occupancy_chart(occupancy_box, info)

        label(
            reservations_box,
            i18n.t("dashboard_reservations_by_room_type"),
            theme.TEXT_LEAD,
            theme.GOLD,
            serif=True,
        ).pack(anchor="w", padx=14, pady=(10, 0))
        self._render_room_type_chart(reservations_box, daily_status)

    def _render_occupancy_chart(self, parent, info):
        figure = Figure(figsize=(5, 2.8), facecolor=theme.PANEL)
        axis = figure.subplots()
        axis.set_facecolor(theme.PANEL)
        values = [info["occupied"], info["free"]]
        colors = [theme.GOLD, theme.FIELD]
        if not sum(values):
            values = [1]
            colors = [theme.FIELD]
        axis.pie(
            values,
            colors=colors,
            startangle=90,
            counterclock=False,
            wedgeprops={"width": 0.42, "edgecolor": theme.PANEL, "linewidth": 2},
        )
        axis.text(
            0,
            0,
            f"{info['rate']:g}%",
            ha="center",
            va="center",
            color=theme.GOLD,
            fontsize=20,
            fontweight="bold",
        )
        legend = axis.legend(
            handles=[
                Patch(facecolor=theme.GOLD, label=i18n.t("occupied")),
                Patch(facecolor=theme.FIELD, label=i18n.t("free")),
            ],
            loc="lower center",
            bbox_to_anchor=(0.5, -0.12),
            ncol=2,
            frameon=False,
            fontsize=9,
        )
        for legend_text in legend.get_texts():
            legend_text.set_color(theme.WHITE)
        axis.set_aspect("equal")
        axis.axis("off")
        figure.subplots_adjust(left=0.1, right=0.9, top=0.98, bottom=0.18)
        self._pack_chart(parent, figure)

    def _render_room_type_chart(self, parent, daily_status):
        counts = {room_type: 0 for room_type in ROOM_TYPES}
        for room, reservation in daily_status:
            if reservation is None:
                continue
            room_type = i18n.source_text(str(room.name)).strip()
            matching_type = next(
                (known_type for known_type in counts if known_type.casefold() == room_type.casefold()),
                room_type,
            )
            counts[matching_type] = counts.get(matching_type, 0) + 1

        room_types = list(counts)
        values = [counts[room_type] for room_type in room_types]
        figure = Figure(figsize=(5, 2.8), facecolor=theme.PANEL)
        axis = figure.subplots()
        axis.set_facecolor(theme.PANEL)
        bars = axis.bar(
            [i18n.translate(room_type) for room_type in room_types],
            values,
            color=theme.GOLD,
            width=0.62,
        )
        max_count = max(values, default=0)
        axis.set_ylim(0, max(max_count + 1, 1) * 1.15)
        for bar, value in zip(bars, values):
            if value == 0:
                continue
            axis.annotate(
                str(value),
                (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                color=theme.WHITE,
                fontsize=9,
                fontweight="bold",
            )
        axis.grid(axis="y", color=theme.FIELD, alpha=0.55, linewidth=0.6)
        axis.set_axisbelow(True)
        axis.yaxis.set_major_locator(MaxNLocator(integer=True))
        axis.tick_params(axis="x", colors=theme.WHITE, labelsize=8, pad=6)
        axis.tick_params(axis="y", colors=theme.MUTED, labelsize=8)
        axis.spines["top"].set_visible(False)
        axis.spines["right"].set_visible(False)
        axis.spines["left"].set_visible(False)
        axis.spines["bottom"].set_color(theme.FIELD)
        figure.subplots_adjust(left=0.06, right=0.98, top=0.96, bottom=0.22)
        self._pack_chart(parent, figure)

    @staticmethod
    def _pack_chart(parent, figure):
        canvas = FigureCanvasTkAgg(figure, master=parent)
        canvas.get_tk_widget().configure(
            bg=theme.PANEL,
            highlightthickness=0,
            borderwidth=0,
        )
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=5, pady=(0, 4))
        canvas.draw()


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
        bind_number_input(self.form.inputs["phone"], format_phone)
        self.form.pack(anchor="w", pady=10)
        button_row(
            self,
            [
                ("Save changes", self.save, "gold"),
                ("Check-In", self.check_in, "gold"),
                (
                    "Check-Out",
                    self.check_out,
                    "gold",
                    {"border_width": 1, "border_color": theme.GOLD_HOVER},
                ),
                (
                    "PDF / QR",
                    self.open_receipt,
                    "gold",
                    {"border_width": 1, "border_color": theme.GOLD_HOVER},
                ),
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
        button(controls, "-7 Days", lambda: self._shift(-7), kind="ghost", width=110).pack(side="left", padx=(0, 6))
        button(controls, "Today", self._go_today, kind="gold", width=90).pack(side="left", padx=(0, 6))
        button(controls, "+7 Days", lambda: self._shift(7), kind="ghost", width=110).pack(side="left", padx=(0, 14))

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
        for col, txt in (
            ("#2E6F40", i18n.t("free")),
            (theme.GOLD, i18n.t("active")),
            ("#3B82F6", i18n.status_label("checked_in")),
            (theme.CALENDAR_COMPLETED, i18n.status_label("completed")),
        ):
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
        today = date.today()
        self.grid_holder.grid_columnconfigure(0, minsize=170)
        ctk.CTkLabel(
            self.grid_holder,
            text=i18n.t("room_label"),
            font=theme.body(11, "bold"),
            text_color=theme.GOLD,
            width=160,
            anchor="w",
        ).grid(
            row=0,
            column=0,
            padx=6,
            pady=6,
            sticky="w",
        )
        for ci, d in enumerate(dates, start=1):
            is_today = d == today
            is_weekend = d.weekday() in (5, 6)
            ctk.CTkLabel(
                self.grid_holder,
                text=f"{d.day:02d}\n{i18n.month_name(d.month, short=True)}",
                font=theme.body(10, "bold"),
                text_color=theme.GOLD if is_today else theme.MUTED,
                fg_color=theme.BRONZE if is_today else theme.BG if is_weekend else theme.PANEL,
                corner_radius=5,
                border_width=1 if is_today else 0,
                border_color=theme.GOLD,
                width=50,
            ).grid(row=0, column=ci, padx=1, pady=4, sticky="nsew")

        for ri, (room, cells) in enumerate(rows, start=1):
            ctk.CTkLabel(
                self.grid_holder,
                text=f"#{room.id} {i18n.translate(room.name)}",
                font=theme.body(11, "bold"),
                text_color=theme.WHITE,
                anchor="w",
                width=160,
            ).grid(row=ri, column=0, padx=6, pady=2, sticky="w")

            for ci, res in enumerate(cells, start=1):
                day = dates[ci - 1]
                is_today = day == today
                is_weekend = day.weekday() in (5, 6)
                if res is None:
                    bg = theme.BG if is_weekend else "#243B2C"
                    fg = theme.MUTED if is_weekend else "#86EFAC"
                    txt = "·"
                    corner_radius = 4
                    padx = 1.5
                else:
                    if res.status == "checked_in":
                        bg, fg = "#1E3A8A", "#BFDBFE"
                    elif res.status == "completed":
                        bg, fg = theme.CALENDAR_COMPLETED, theme.WHITE
                    else:
                        bg, fg = theme.GOLD, theme.BG
                    corner_radius = 0
                    padx = 0
                    cell_index = ci - 1
                    previous_reservation = cells[cell_index - 1] if cell_index else None
                    show_name = previous_reservation is None or (
                        previous_reservation.reservation_id != res.reservation_id
                    )
                    txt = res.guest.first_name if show_name else ""
                cell = ctk.CTkLabel(
                    self.grid_holder,
                    text=txt,
                    fg_color=bg,
                    text_color=fg,
                    corner_radius=corner_radius,
                    border_width=1 if is_today else 0,
                    border_color=theme.GOLD,
                    width=48,
                    height=22,
                    font=theme.body(9, "bold"),
                    cursor="hand2" if res is not None else "arrow",
                )
                cell.grid(row=ri, column=ci, padx=padx, pady=2, sticky="nsew")
                if res is not None:
                    cell.bind(
                        "<Button-1>",
                        lambda _event, current_room=room, reservation=res: self._show_reservation_details(
                            current_room,
                            reservation,
                        ),
                    )

    def _show_reservation_details(self, room, reservation):
        branch = self.hotel.get_branch(reservation.branch_id)
        popup = ctk.CTkToplevel(self)
        popup.title(i18n.t("calendar_reservation_details"))
        popup.transient(self.winfo_toplevel())
        popup.configure(fg_color=theme.BG)
        popup.resizable(False, False)

        details = ctk.CTkFrame(popup, fg_color=theme.PANEL, corner_radius=12)
        details.pack(fill="both", expand=True, padx=14, pady=14)
        label(
            details,
            i18n.t("calendar_reservation_details"),
            theme.TEXT_TITLE,
            theme.GOLD,
            serif=True,
        ).pack(anchor="w", padx=14, pady=(12, 8))

        values = [
            (i18n.t("calendar_reservation_number"), reservation.reservation_id),
            (i18n.t("guest"), reservation.guest.full_name),
            (i18n.t("branch"), branch.city if branch else reservation.branch_id),
            (i18n.t("room_label"), f"#{room.id} {i18n.translate(room.name)}"),
            (i18n.t("check_in"), reservation.check_in),
            (i18n.t("check_out"), reservation.check_out),
            (i18n.t("status"), i18n.status_label(reservation.status)),
            (i18n.t("total"), i18n.format_price(reservation.total_price, branch)),
        ]
        for caption, value in values:
            row = ctk.CTkFrame(details, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=3)
            row.grid_columnconfigure(1, weight=1)
            label(row, caption, 12, theme.MUTED, width=112, anchor="w").grid(
                row=0,
                column=0,
                sticky="w",
                padx=(0, 8),
            )
            label(
                row,
                str(value),
                12,
                theme.WHITE,
                weight="bold",
                wraplength=245,
                justify="left",
                anchor="w",
            ).grid(row=0, column=1, sticky="w")

        button(details, "Close", popup.destroy, kind="gold", width=100, height=32).pack(
            anchor="e",
            padx=14,
            pady=(8, 12),
        )
        popup.update_idletasks()
        width = max(420, popup.winfo_reqwidth())
        height = max(460, popup.winfo_reqheight())
        x = self.winfo_rootx() + (self.winfo_width() - width) // 2
        y = self.winfo_rooty() + (self.winfo_height() - height) // 2
        popup.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        popup.grab_set()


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
        table.tree.tag_configure("vip", foreground=theme.GOLD)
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
                    g["tier"],
                ],
            )
            for idx, g in enumerate(guests, start=1)
        ]
        table.fill(rows)
        for idx, guest in enumerate(guests, start=1):
            if guest["tier"] == "VIP":
                table.tree.item(str(idx), tags=("vip",))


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
                ("Average Rating", f"{avg:.1f}/5" if cnt else "—"),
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
            rating = rv.get("rating", 5)
            label(
                box,
                f"{rating}/5   {rv.get('guest_name')}  ·  {rv.get('created_at')}",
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
