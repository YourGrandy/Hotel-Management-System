import datetime
from pathlib import Path
from tkinter import messagebox
import customtkinter as ctk
from tkcalendar import DateEntry
from . import theme
from .widgets import label, entry, button
from services.hotel_system import HotelSystem

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

ASSETS_ROOMS_DIR = Path(__file__).resolve().parent.parent / "assets" / "rooms"


class CustomerPanel(ctk.CTkFrame):

    def __init__(self, parent_window, hotel=None):
        super().__init__(master=parent_window, fg_color=theme.BG)
        self.parent_window = parent_window
        self.hotel = hotel if hotel is not None else HotelSystem()
        self._room_images_cache = {}

        ctk.set_appearance_mode("dark")

        self.create_header()
        self.create_tabs()
        self.create_search_tab_widgets()
        self.create_manage_tab_widgets()

        self.check_availability()

    def _get_room_image(self, room, size=(170, 110)):
        if not HAS_PIL:
            return None

        type_key = "".join(ch for ch in str(room.name).lower() if ch.isalnum()) or f"room_{room.id}"
        cache_key = (type_key, size)
        if cache_key in self._room_images_cache:
            return self._room_images_cache[cache_key]

        local_path = None
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            candidate = ASSETS_ROOMS_DIR / f"{type_key}{ext}"
            if candidate.exists():
                local_path = candidate
                break

        if local_path is None:
            return None

        try:
            resample = getattr(Image, "Resampling", Image).LANCZOS
            with Image.open(local_path) as img:
                fitted = ImageOps.fit(img.convert("RGB"), size, method=resample)
            ctk_img = ctk.CTkImage(light_image=fitted, dark_image=fitted, size=size)
            self._room_images_cache[cache_key] = ctk_img
            return ctk_img
        except Exception:
            return None

    def create_header(self):
        self.header_frame = ctk.CTkFrame(master=self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=35, pady=(20, 10))

        self.back_button = button(
            self.header_frame,
            text="←  Return",
            width=120,
            height=38,
            corner_radius=19,
            kind="ghost",
            border_width=1,
            border_color=theme.FIELD,
            command=self.go_back_to_welcome
        )
        self.back_button.pack(side="left")

        self.title_label = label(
            self.header_frame,
            text="L O F T H O U S E   |   R O O M S  &  R E S E R V A T I O N S",
            size=20,
            color=theme.GOLD,
            serif=True
        )
        self.title_label.pack(side="left", padx=25)

    def create_tabs(self):
        self.tab_view = ctk.CTkTabview(
            master=self,
            corner_radius=20,
            fg_color=theme.BG,
            border_width=1,
            border_color=theme.FIELD,
            segmented_button_fg_color=theme.PANEL,
            segmented_button_selected_color=theme.GOLD,
            segmented_button_selected_hover_color=theme.GOLD_HOVER,
            segmented_button_unselected_color=theme.PANEL,
            segmented_button_unselected_hover_color=theme.FIELD,
            text_color=theme.WHITE
        )
        self.tab_view.pack(fill="both", expand=True, padx=35, pady=(5, 25))

        self.tab_view._segmented_button.configure(
            font=theme.heading(12),
            height=40,
            corner_radius=16
        )
        self.tab_view.configure(text_color_disabled=theme.MUTED)

        self.search_rooms_tab = self.tab_view.add("01  |  Discover & Reserve")
        self.manage_reservation_tab = self.tab_view.add("02  |  My Reservation")

    def create_search_tab_widgets(self):
        booking_bar = ctk.CTkFrame(
            master=self.search_rooms_tab,
            fg_color=theme.PANEL,
            corner_radius=20,
            border_width=1,
            border_color=theme.FIELD
        )
        booking_bar.pack(fill="x", padx=20, pady=(18, 15))

        today = datetime.date.today()
        tomorrow = today + datetime.timedelta(days=1)

        checkin_box = ctk.CTkFrame(master=booking_bar, fg_color="transparent")
        checkin_box.pack(side="left", padx=(25, 15), pady=16)

        label(
            checkin_box,
            text="CHECK-IN DATE",
            size=10,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w")

        self.checkin_entry = DateEntry(
            master=checkin_box,
            width=15,
            background=theme.GOLD,
            foreground=theme.BG,
            normalbackground=theme.WHITE,
            normalforeground=theme.BG,
            weekendbackground=theme.WHITE,
            weekendforeground=theme.BG,
            selectbackground=theme.GOLD,
            selectforeground=theme.BG,
            disableddaybackground=theme.PANEL,
            disableddayforeground=theme.MUTED,
            borderwidth=0,
            date_pattern="yyyy-mm-dd",
            mindate=today,
            font=theme.body(11)
        )
        self.checkin_entry.set_date(today)
        self.checkin_entry.pack(pady=(5, 0), ipady=4)
        self.checkin_entry.bind("<<DateEntrySelected>>", self.on_checkin_selected)

        checkout_box = ctk.CTkFrame(master=booking_bar, fg_color="transparent")
        checkout_box.pack(side="left", padx=15, pady=16)

        label(
            checkout_box,
            text="CHECK-OUT DATE",
            size=10,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w")

        self.checkout_entry = DateEntry(
            master=checkout_box,
            width=15,
            background=theme.GOLD,
            foreground=theme.BG,
            normalbackground=theme.WHITE,
            normalforeground=theme.BG,
            weekendbackground=theme.WHITE,
            weekendforeground=theme.BG,
            selectbackground=theme.GOLD,
            selectforeground=theme.BG,
            disableddaybackground=theme.PANEL,
            disableddayforeground=theme.MUTED,
            borderwidth=0,
            date_pattern="yyyy-mm-dd",
            mindate=tomorrow,
            font=theme.body(11)
        )
        self.checkout_entry.set_date(tomorrow)
        self.checkout_entry.pack(pady=(5, 0), ipady=4)

        guests_box = ctk.CTkFrame(master=booking_bar, fg_color="transparent")
        guests_box.pack(side="left", padx=15, pady=16)

        label(
            guests_box,
            text="GUESTS",
            size=10,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w")

        rooms = self.hotel.load_rooms()
        max_capacity = max((r.capacity for r in rooms), default=4)
        guest_options = [str(i) for i in range(1, max(1, max_capacity) + 1)]

        self.guests_menu = ctk.CTkOptionMenu(
            master=guests_box,
            values=guest_options,
            width=95,
            height=34,
            corner_radius=14,
            fg_color=theme.FIELD,
            button_color=theme.GOLD,
            button_hover_color=theme.GOLD_HOVER,
            text_color=theme.WHITE,
            dropdown_fg_color=theme.PANEL,
            dropdown_hover_color=theme.FIELD,
            dropdown_text_color=theme.WHITE,
            font=theme.body(13, "bold")
        )
        self.guests_menu.set("2" if "2" in guest_options else guest_options[0])
        self.guests_menu.pack(pady=(5, 0))

        buttons_box = ctk.CTkFrame(master=booking_bar, fg_color="transparent")
        buttons_box.pack(side="right", padx=25, pady=16)

        search_button = button(
            buttons_box,
            text="Check Availability",
            width=175,
            height=42,
            corner_radius=21,
            kind="gold",
            command=self.check_availability
        )
        search_button.pack(side="left", padx=(0, 10))

        show_all_button = button(
            buttons_box,
            text="All Rooms",
            width=115,
            height=42,
            corner_radius=21,
            kind="ghost",
            border_width=1,
            border_color=theme.GOLD,
            command=self.show_all_rooms
        )
        show_all_button.pack(side="left")

        self.rooms_list_frame = ctk.CTkScrollableFrame(
            master=self.search_rooms_tab,
            fg_color=theme.PANEL,
            corner_radius=20,
            border_width=1,
            border_color=theme.FIELD
        )
        self.rooms_list_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))

    def _get_selected_guests(self) -> int:
        return int(self.guests_menu.get())

    def check_availability(self):
        guests = self._get_selected_guests()
        checkin = self.checkin_entry.get_date()
        checkout = self.checkout_entry.get_date()

        if checkout <= checkin:
            messagebox.showwarning("Invalid Dates", "Check-out date must be after check-in date.")
            return

        rooms_status = [
            (room, available)
            for room, available in self.hotel.get_rooms_with_availability(checkin, checkout)
            if room.capacity >= guests and available
        ]
        self._render_room_cards(rooms_status, checkin, checkout)

    def show_all_rooms(self):
        checkin = self.checkin_entry.get_date()
        checkout = self.checkout_entry.get_date()
        if checkout <= checkin:
            messagebox.showwarning("Invalid Dates", "Check-out date must be after check-in date.")
            return

        rooms_status = self.hotel.get_rooms_with_availability(checkin, checkout)
        self._render_room_cards(rooms_status, checkin, checkout)

    def _render_room_cards(self, rooms_status, checkin, checkout):
        for widget in self.rooms_list_frame.winfo_children():
            widget.destroy()

        if not rooms_status:
            label(
                self.rooms_list_frame,
                text="No rooms match your criteria for the selected dates.",
                size=14,
                color=theme.MUTED,
                serif=True
            ).pack(pady=80)
            return

        nights = max(1, (checkout - checkin).days)

        for room, available in rooms_status:
            card = ctk.CTkFrame(
                master=self.rooms_list_frame,
                fg_color=theme.BG,
                corner_radius=16,
                border_width=1,
                border_color=theme.GOLD if available else theme.FIELD
            )
            card.pack(fill="x", padx=15, pady=8)

            room_img = self._get_room_image(room, size=(170, 110))
            if room_img is not None:
                img_frame = ctk.CTkFrame(
                    master=card,
                    fg_color=theme.PANEL,
                    corner_radius=12,
                    border_width=1,
                    border_color=theme.GOLD if available else theme.FIELD
                )
                img_frame.pack(side="left", padx=(16, 0), pady=14)

                img_lbl = ctk.CTkLabel(master=img_frame, text="", image=room_img)
                img_lbl.pack(padx=3, pady=3)

            left_col = ctk.CTkFrame(master=card, fg_color="transparent")
            left_col.pack(side="left", fill="both", expand=True, padx=18, pady=15)

            title_row = ctk.CTkFrame(master=left_col, fg_color="transparent")
            title_row.pack(anchor="w")

            label(
                title_row,
                text=f"Room #{room.id}  —  {room.name}",
                size=16,
                color=theme.GOLD,
                serif=True
            ).pack(side="left")

            label(
                title_row,
                text=f"   •   Max {room.capacity} {'Guest' if room.capacity == 1 else 'Guests'}",
                size=12,
                color=theme.MUTED
            ).pack(side="left")

            desc_lbl = label(
                left_col,
                text=room.description,
                size=12,
                color=theme.WHITE
            )
            desc_lbl.configure(wraplength=420, justify="left")
            desc_lbl.pack(anchor="w", fill="x", pady=(6, 0))
            left_col.bind(
                "<Configure>",
                lambda event, lbl=desc_lbl: lbl.configure(wraplength=max(200, event.width - 25))
            )

            right_col = ctk.CTkFrame(master=card, fg_color="transparent")
            right_col.pack(side="right", padx=20, pady=15)

            total_price = room.price * nights
            label(
                right_col,
                text=f"${room.price:.2f} / night",
                size=15,
                color=theme.WHITE,
                serif=True
            ).pack(anchor="e")

            label(
                right_col,
                text=f"Total ({nights} {'night' if nights == 1 else 'nights'}): ${total_price:.2f}",
                size=12,
                color=theme.GOLD
            ).pack(anchor="e", pady=(2, 8))

            if available:
                button(
                    right_col,
                    text="Reserve Room",
                    width=145,
                    height=36,
                    corner_radius=18,
                    kind="gold",
                    command=lambda r=room: self._open_booking_dialog(r, checkin, checkout)
                ).pack(anchor="e")
            else:
                booked_btn = button(
                    right_col,
                    text="Booked on Dates",
                    width=145,
                    height=36,
                    corner_radius=18,
                    kind="ghost",
                    border_width=1,
                    border_color=theme.RED,
                    command=lambda: None
                )
                booked_btn.configure(state="disabled", text_color=theme.RED)
                booked_btn.pack(anchor="e")

    def _center_dialog(self, dialog, width: int, height: int):
        root = self.winfo_toplevel()
        dialog.transient(root)
        root.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - width) // 2
        y = root.winfo_rooty() + (root.winfo_height() - height) // 2
        dialog.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

    def _open_booking_dialog(self, room, checkin, checkout):
        guests_count = self._get_selected_guests()

        if guests_count > room.capacity:
            messagebox.showwarning(
                "Capacity Exceeded",
                f"Room #{room.id} ({room.name}) can accommodate a maximum of {room.capacity} "
                f"{'guest' if room.capacity == 1 else 'guests'}. Please select a larger room or reduce the number of guests."
            )
            return

        nights = max(1, (checkout - checkin).days)
        total_price = room.price * nights

        dialog = ctk.CTkToplevel(self)
        dialog.title("Complete Your Reservation")
        dialog.configure(fg_color=theme.BG)
        dialog.resizable(False, False)
        self._center_dialog(dialog, 470, 535)
        dialog.grab_set()

        btn_row = ctk.CTkFrame(master=dialog, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=25, pady=(10, 20))

        summary = ctk.CTkFrame(
            master=dialog,
            fg_color=theme.PANEL,
            corner_radius=16,
            border_width=1,
            border_color=theme.GOLD
        )
        summary.pack(fill="x", padx=25, pady=(20, 15))

        label(
            summary,
            text=f"Room #{room.id} — {room.name}",
            size=16,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w", padx=18, pady=(14, 4))

        label(
            summary,
            text=f"Check-in: {checkin.isoformat()}    |    Check-out: {checkout.isoformat()}",
            size=12,
            color=theme.WHITE
        ).pack(anchor="w", padx=18)

        label(
            summary,
            text=f"Guests: {guests_count}    |    Total ({nights} {'night' if nights == 1 else 'nights'}):  ${total_price:.2f}",
            size=13,
            color=theme.GOLD
        ).pack(anchor="w", padx=18, pady=(4, 14))

        form = ctk.CTkFrame(master=dialog, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=25)

        label(form, text="FULL NAME *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(4, 2))
        name_entry = entry(form, text="e.g. John Doe", width=420, height=36)
        name_entry.pack(fill="x", pady=(0, 10))

        label(form, text="EMAIL ADDRESS *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(4, 2))
        email_entry = entry(form, text="e.g. john@example.com", width=420, height=36)
        email_entry.pack(fill="x", pady=(0, 10))

        label(form, text="PHONE NUMBER *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(4, 2))
        phone_entry = entry(form, text="e.g. +387 61 123 456", width=420, height=36)
        phone_entry.pack(fill="x", pady=(0, 10))

        def submit_booking(event=None):
            guest_name = name_entry.get().strip()
            guest_email = email_entry.get().strip()
            guest_phone = phone_entry.get().strip()

            if not guest_name or not guest_email or not guest_phone:
                messagebox.showwarning("Missing Details", "Please fill in your name, email, and phone number.", parent=dialog)
                return

            try:
                new_reservation = self.hotel.create_reservation(
                    room=room,
                    guest_name=guest_name,
                    guest_email=guest_email,
                    guest_phone=guest_phone,
                    checkin=checkin,
                    checkout=checkout,
                    guests_count=guests_count
                )
            except ValueError as err:
                messagebox.showwarning("Invalid Reservation", str(err), parent=dialog)
                return

            dialog.destroy()
            messagebox.showinfo(
                "Reservation Confirmed",
                f"Your room has been reserved!\n\nReservation Code: {new_reservation.reservation_id}\n"
                f"Save this code to view, edit, or cancel your booking in 'My Reservation'."
            )

            self.check_availability()
            self.lookup_entry.delete(0, "end")
            self.lookup_entry.insert(0, new_reservation.reservation_id)

        for field in (name_entry, email_entry, phone_entry):
            field.bind("<Return>", submit_booking)
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        name_entry.focus_set()

        button(
            btn_row,
            text="Cancel",
            width=120,
            height=40,
            corner_radius=20,
            kind="ghost",
            border_width=1,
            border_color=theme.FIELD,
            command=dialog.destroy
        ).pack(side="left")

        button(
            btn_row,
            text="Confirm Booking",
            width=200,
            height=40,
            corner_radius=20,
            kind="gold",
            command=submit_booking
        ).pack(side="right")

    def create_manage_tab_widgets(self):
        search_bar = ctk.CTkFrame(
            master=self.manage_reservation_tab,
            fg_color=theme.PANEL,
            corner_radius=20,
            border_width=1,
            border_color=theme.FIELD
        )
        search_bar.pack(fill="x", padx=20, pady=(18, 15))

        left_box = ctk.CTkFrame(master=search_bar, fg_color="transparent")
        left_box.pack(side="left", padx=25, pady=16)

        label(
            left_box,
            text="EXACT RESERVATION CODE, EMAIL, OR PHONE",
            size=10,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w")

        self.lookup_entry = entry(
            left_box,
            text="e.g. LH-7B3200 or john@example.com",
            width=360,
            height=36
        )
        self.lookup_entry.configure(corner_radius=14)
        self.lookup_entry.pack(pady=(5, 0))
        self.lookup_entry.bind("<Return>", lambda e: self._search_reservations())

        right_box = ctk.CTkFrame(master=search_bar, fg_color="transparent")
        right_box.pack(side="right", padx=25, pady=16)

        button(
            right_box,
            text="Find Reservation",
            width=175,
            height=42,
            corner_radius=21,
            kind="gold",
            command=self._search_reservations
        ).pack(side="left")

        self.my_reservations_frame = ctk.CTkScrollableFrame(
            master=self.manage_reservation_tab,
            fg_color=theme.PANEL,
            corner_radius=20,
            border_width=1,
            border_color=theme.FIELD
        )
        self.my_reservations_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        label(
            self.my_reservations_frame,
            text="Enter your exact Reservation Code, Email, or Phone above to view, edit, or cancel your booking.",
            size=13,
            color=theme.MUTED,
            serif=True
        ).pack(pady=80)

    def _search_reservations(self):
        query = self.lookup_entry.get().strip()
        if not query:
            messagebox.showinfo("Search Required", "Please enter your exact reservation code, email, or phone number.")
            return

        matches = self.hotel.search_reservations(query)

        for widget in self.my_reservations_frame.winfo_children():
            widget.destroy()

        if not matches:
            label(
                self.my_reservations_frame,
                text="No reservations found matching your details.",
                size=14,
                color=theme.MUTED,
                serif=True
            ).pack(pady=80)
            return

        for res in reversed(matches):
            is_active = res.status != "cancelled"
            contact_detail = res.guest.email or res.guest.phone
            contact_text = f" ({contact_detail})" if contact_detail else ""

            card = ctk.CTkFrame(
                master=self.my_reservations_frame,
                fg_color=theme.BG,
                corner_radius=16,
                border_width=1,
                border_color=theme.GOLD if is_active else theme.RED
            )
            card.pack(fill="x", padx=15, pady=8)

            left_col = ctk.CTkFrame(master=card, fg_color="transparent")
            left_col.pack(side="left", fill="both", expand=True, padx=20, pady=15)

            top_row = ctk.CTkFrame(master=left_col, fg_color="transparent")
            top_row.pack(anchor="w")

            label(
                top_row,
                text=f"Code: {res.reservation_id}   |   Room #{res.room_id} ({res.room_name})",
                size=15,
                color=theme.GOLD,
                serif=True
            ).pack(side="left")

            label(
                top_row,
                text=f"    [{res.status.upper()}]",
                size=12,
                color=theme.GOLD if is_active else theme.RED
            ).pack(side="left")

            label(
                left_col,
                text=f"Guest: {res.guest.full_name}{contact_text}   •   Guests: {res.guests_count}",
                size=12,
                color=theme.WHITE
            ).pack(anchor="w", pady=(6, 2))

            label(
                left_col,
                text=f"Stay: {res.check_in}  →  {res.check_out}",
                size=12,
                color=theme.MUTED
            ).pack(anchor="w")

            right_col = ctk.CTkFrame(master=card, fg_color="transparent")
            right_col.pack(side="right", padx=20, pady=15)

            label(
                right_col,
                text=f"{res.nights} {'night' if res.nights == 1 else 'nights'} × ${float(res.price_per_night):.2f}",
                size=12,
                color=theme.MUTED
            ).pack(anchor="e")

            label(
                right_col,
                text=f"Total: ${float(res.total_price):.2f}",
                size=15,
                color=theme.WHITE,
                serif=True
            ).pack(anchor="e", pady=(2, 8))

            if is_active:
                actions_row = ctk.CTkFrame(master=right_col, fg_color="transparent")
                actions_row.pack(anchor="e")

                button(
                    actions_row,
                    text="Edit Booking",
                    width=130,
                    height=36,
                    corner_radius=18,
                    kind="ghost",
                    border_width=1,
                    border_color=theme.GOLD,
                    command=lambda r=res: self._open_edit_dialog(r)
                ).pack(side="left", padx=(0, 8))

                button(
                    actions_row,
                    text="Cancel Booking",
                    width=135,
                    height=36,
                    corner_radius=18,
                    kind="danger",
                    command=lambda rid=res.reservation_id: self._cancel_reservation(rid)
                ).pack(side="left")

    def _open_edit_dialog(self, reservation):
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Edit Reservation {reservation.reservation_id}")
        dialog.configure(fg_color=theme.BG)
        dialog.resizable(False, False)
        self._center_dialog(dialog, 470, 560)
        dialog.grab_set()

        btn_row = ctk.CTkFrame(master=dialog, fg_color="transparent")
        btn_row.pack(side="bottom", fill="x", padx=25, pady=(10, 20))

        summary = ctk.CTkFrame(
            master=dialog,
            fg_color=theme.PANEL,
            corner_radius=16,
            border_width=1,
            border_color=theme.GOLD
        )
        summary.pack(fill="x", padx=25, pady=(20, 15))

        label(
            summary,
            text=f"{reservation.reservation_id}  —  Room #{reservation.room_id} ({reservation.room_name})",
            size=15,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w", padx=18, pady=(14, 4))

        label(
            summary,
            text=f"Guest: {reservation.guest.full_name}   •   Rate: ${reservation.price_per_night:.2f} / night",
            size=12,
            color=theme.WHITE
        ).pack(anchor="w", padx=18, pady=(0, 14))

        form = ctk.CTkFrame(master=dialog, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=25)

        today = datetime.date.today()
        try:
            cur_in = datetime.date.fromisoformat(str(reservation.check_in)[:10])
            cur_out = datetime.date.fromisoformat(str(reservation.check_out)[:10])
        except ValueError:
            cur_in = today
            cur_out = today + datetime.timedelta(days=1)

        initial_in = max(today, cur_in)
        min_initial_out = initial_in + datetime.timedelta(days=1)
        initial_out = max(min_initial_out, cur_out)

        dates_row = ctk.CTkFrame(master=form, fg_color="transparent")
        dates_row.pack(fill="x", pady=(4, 12))

        in_col = ctk.CTkFrame(master=dates_row, fg_color="transparent")
        in_col.pack(side="left", expand=True, fill="x", padx=(0, 8))
        label(in_col, text="NEW CHECK-IN *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(0, 4))
        edit_checkin = DateEntry(
            master=in_col,
            width=16,
            background=theme.GOLD,
            foreground=theme.BG,
            normalbackground=theme.WHITE,
            normalforeground=theme.BG,
            weekendbackground=theme.WHITE,
            weekendforeground=theme.BG,
            selectbackground=theme.GOLD,
            selectforeground=theme.BG,
            borderwidth=0,
            date_pattern="yyyy-mm-dd",
            mindate=today,
            font=theme.body(11)
        )
        edit_checkin.set_date(initial_in)
        edit_checkin.pack(anchor="w", ipady=4)

        out_col = ctk.CTkFrame(master=dates_row, fg_color="transparent")
        out_col.pack(side="left", expand=True, fill="x", padx=(8, 0))
        label(out_col, text="NEW CHECK-OUT *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(0, 4))
        edit_checkout = DateEntry(
            master=out_col,
            width=16,
            background=theme.GOLD,
            foreground=theme.BG,
            normalbackground=theme.WHITE,
            normalforeground=theme.BG,
            weekendbackground=theme.WHITE,
            weekendforeground=theme.BG,
            selectbackground=theme.GOLD,
            selectforeground=theme.BG,
            borderwidth=0,
            date_pattern="yyyy-mm-dd",
            mindate=min_initial_out,
            font=theme.body(11)
        )
        edit_checkout.set_date(initial_out)
        edit_checkout.pack(anchor="w", ipady=4)

        def on_edit_checkin_selected(event):
            selected_in = edit_checkin.get_date()
            min_out = selected_in + datetime.timedelta(days=1)
            edit_checkout.configure(mindate=min_out)
            if edit_checkout.get_date() < min_out:
                edit_checkout.set_date(min_out)

        edit_checkin.bind("<<DateEntrySelected>>", on_edit_checkin_selected)

        label(form, text="EMAIL ADDRESS *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(4, 2))
        email_entry = entry(form, text="e.g. john@example.com", width=420, height=36)
        email_entry.insert(0, reservation.guest.email)
        email_entry.pack(fill="x", pady=(0, 10))

        label(form, text="PHONE NUMBER *", size=11, color=theme.GOLD, serif=True).pack(anchor="w", pady=(4, 2))
        phone_entry = entry(form, text="e.g. +387 61 123 456", width=420, height=36)
        phone_entry.insert(0, reservation.guest.phone)
        phone_entry.pack(fill="x", pady=(0, 10))

        def save_changes(event=None):
            new_in = edit_checkin.get_date()
            new_out = edit_checkout.get_date()
            new_email = email_entry.get().strip()
            new_phone = phone_entry.get().strip()

            try:
                updated = self.hotel.update_reservation(
                    reservation_id=reservation.reservation_id,
                    guest_email=new_email,
                    guest_phone=new_phone,
                    new_checkin=new_in,
                    new_checkout=new_out
                )
            except ValueError as err:
                messagebox.showwarning("Cannot Update", str(err), parent=dialog)
                return

            dialog.destroy()
            messagebox.showinfo(
                "Reservation Updated",
                f"Reservation {updated.reservation_id} has been updated.\nNew Total: ${updated.total_price:.2f}"
            )
            self.check_availability()
            self.lookup_entry.delete(0, "end")
            self.lookup_entry.insert(0, updated.reservation_id)
            self._search_reservations()

        for field in (email_entry, phone_entry):
            field.bind("<Return>", save_changes)
        dialog.bind("<Escape>", lambda e: dialog.destroy())

        button(
            btn_row,
            text="Cancel",
            width=120,
            height=40,
            corner_radius=20,
            kind="ghost",
            border_width=1,
            border_color=theme.FIELD,
            command=dialog.destroy
        ).pack(side="left")

        button(
            btn_row,
            text="Save Changes",
            width=200,
            height=40,
            corner_radius=20,
            kind="gold",
            command=save_changes
        ).pack(side="right")

    def _cancel_reservation(self, reservation_id):
        confirm = messagebox.askyesno(
            "Cancel Reservation",
            f"Are you sure you want to cancel reservation {reservation_id}?"
        )
        if not confirm:
            return

        self.hotel.cancel_reservation(reservation_id)
        messagebox.showinfo("Cancelled", f"Reservation {reservation_id} has been cancelled.")
        self.check_availability()
        if self.lookup_entry.get().strip():
            self._search_reservations()

    def on_checkin_selected(self, event):
        selected_checkin = self.checkin_entry.get_date()
        min_checkout = selected_checkin + datetime.timedelta(days=1)

        self.checkout_entry.configure(mindate=min_checkout)

        if self.checkout_entry.get_date() < min_checkout:
            self.checkout_entry.set_date(min_checkout)

    def go_back_to_welcome(self):
        from gui.welcome import WelcomeScreen

        self.destroy()
        welcome_screen = WelcomeScreen(self.parent_window, self.hotel)
        welcome_screen.pack(fill="both", expand=True)