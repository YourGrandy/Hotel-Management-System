from __future__ import annotations

import customtkinter as ctk
from .widgets import button, label
from . import theme
from .topbar_controls import create_lang_currency_bar
from .admin_reports import Dashboard, Rooms, Reservations, CalendarView, GuestsView, FeedbackView
from .admin_analytics import Analytics

SECTIONS = {
    "Dashboard": Dashboard,
    "Analytics": Analytics,
    "Rooms": Rooms,
    "Reservations": Reservations,
    "Calendar": CalendarView,
    "Guests": GuestsView,
    "Feedback": FeedbackView,
}
# how often the panel checks whether rooms or reservations were changed elsewhere
AUTO_REFRESH_MS = 2000


class MyAdminPage(ctk.CTkFrame):
    def __init__(self, master, app, **options):
        super().__init__(master, fg_color=theme.BG)
        self.holder = None
        self.view = None
        self.menu_buttons = {}
        self.app = app
        self.hotel = app.hotel
        self.current_section = "Dashboard"
        self.current_view = None
        if self.app.jarvis is not None:
            self.app.jarvis.hide_overlay()

        menu = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=theme.PANEL)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)
        button_frame = ctk.CTkFrame(menu, width=250, corner_radius=0, fg_color="transparent")

        brand_name = label(menu, text="LoftHouse", serif=True, size=30)
        admin_sidebar_label = label(menu, "ADMINISTRATION", color=theme.GOLD, size=14)
        for btn in SECTIONS:
            self.menu_buttons[btn] = button(
                button_frame,
                text=btn,
                command=lambda n=btn: self.open(n),
                kind="ghost",
                width=190,
                weight="normal",
                size=16,
                height=40,
            )
            self.menu_buttons[btn].pack(pady=3, fill="x")
            self.menu_buttons[btn].pack_propagate(False)

        brand_name.pack(pady=(24, 4))
        admin_sidebar_label.pack(pady=(0, 14))
        create_lang_currency_bar(
            menu,
            on_change=self._refresh_localized_page,
        ).pack(pady=(0, 20))
        button_frame.pack(fill="x", padx=20)
        button_frame.pack_propagate(False)
        log_out_btn = button(menu, text="Log out", command=self.logout, width=190, height=44)
        log_out_btn.pack(side="bottom", pady=24, padx=20, fill="x")
        log_out_btn.pack_propagate(False)

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(expand=True, fill="both", side="left")
        self.open("Dashboard")

    def open(self, name):
        self.current_section = name
        if self.holder:
            self.holder.destroy()
        for key, item in self.menu_buttons.items():
            item.configure(fg_color=theme.FIELD if name == key else "transparent")
        self.holder = ctk.CTkFrame(self.content, fg_color=theme.BG)
        self.holder.pack(fill="both", expand=True, padx=20, pady=20)
        section = ctk.CTkScrollableFrame(
            self.holder, fg_color=theme.BG, border_color=theme.WHITE, border_width=1, corner_radius=20
        )
        section.pack(fill="both", expand=True)
        label(section, name, 30, theme.GOLD, serif=True).pack(anchor="w", pady=(0, 12))
        view = SECTIONS[name](section, self.hotel)
        view.pack(fill="both", expand=True)
        self.current_view = view

    def _refresh_localized_page(self):
        selected_day = None
        if self.current_section == "Dashboard":
            selected_day = self.current_view.displayed_day

        self.app.refresh_current_page()

        if selected_day is not None:
            dashboard = self.app.page.current_view
            dashboard.form.set("date", selected_day)
            dashboard.refresh()

    def logout(self):
        self.app.is_admin = False
        self.app.show("customer")
