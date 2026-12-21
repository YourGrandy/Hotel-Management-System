from __future__ import annotations

import datetime
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageTk
from tkcalendar import DateEntry
from models.entities import DEFAULT_BRANCH_ID
from services import gmaps, i18n, pricing as pricing_svc
from services.phone import (
    PHONE_COUNTRY_DETAILS,
    PHONE_COUNTRY_OPTIONS,
    combine_phone_number,
    validate_local_phone_number,
)
from . import theme
from .widgets import label, entry, button, text, scale_of
from .number_input import bind_number_input, format_phone
from .payment import PaymentDialog
from .receipt_dialog import show_receipt_dialog
from .topbar_controls import create_lang_currency_bar

PROJECT_DIR = Path(__file__).resolve().parent.parent
ASSETS_ROOMS_DIR = PROJECT_DIR / "assets" / "rooms"
BRANCH_ASSETS_DIR = PROJECT_DIR / "assets" / "branches"  # <branch id>/hero.jpg and <room type>.jpg
WORLD_MAP = PROJECT_DIR / "img" / "world-map.png"
# the map image is an equirectangular projection cut to these latitudes (no Antarctica)
MAP_LAT_TOP = 84.0
MAP_LAT_BOTTOM = -58.0

# Layout sizes in logical pixels (CustomTkinter multiplies them by the screen scaling)
MAX_CONTENT_WIDTH = 1140
SIDE_PADDING = 32
MAX_WHEEL_STEP = 180
# smooth wheel scrolling: every frame the page covers part of the way left to the target;
# after one half-life half of the distance is done, so a wheel notch settles in about 0.2 s
SCROLL_FRAME_MS = 15
SCROLL_HALF_LIFE_MS = 30
SCROLL_SPY_INTERVAL_MS = 80
WHEEL_DEDUP_SECONDS = 0.05
HERO_HEIGHT = 430
BAR_HEIGHT = 124
BAR_MARGIN = 48          # the booking bar is narrower than the hero, as in the reference design
BAR_PADDING = 32
SEARCH_BUTTON_SIZE = 56
CARD_WIDTH = 264
CARD_GAP = 24
CARD_IMAGE_HEIGHT = 170
STORY_WIDTH = 352

DATE_STYLE = "Loft.DateEntry"
STATUS_COLORS = theme.RESERVATION_STATUS_COLORS

# sample guest reviews for the testimonials section
TESTIMONIALS = [
    ("Anna K.", "Saint Petersburg",
     "A quiet room right by the canal and staff who helped with everything. Booking took less than a minute."),
    ("Lukas M.", "Berlin",
     "Clean, modern and close to everything. I changed my dates online myself, no phone calls needed."),
    ("Haruto S.", "Okinawa",
     "We stayed with the whole family in a spacious room near the sea. We will definitely come back."),
]


def plural(count, word):
    if i18n.get_lang() == "tr":
        tr_words = {
            "room": "oda",
            "room type": "oda tipi",
            "guest": "misafir",
            "night": "gece",
        }
        return f"{count} {tr_words.get(word, i18n.translate(word))}"
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def rounded_mask(size, radius, corners=(True, True, True, True)):
    """Mask with rounded corners. It is drawn 3x bigger and scaled down, so the edges are smooth."""
    factor = 3
    big = Image.new("L", (size[0] * factor, size[1] * factor), 0)
    ImageDraw.Draw(big).rounded_rectangle(
        (0, 0, big.width - 1, big.height - 1), radius=radius * factor, fill=255, corners=corners
    )
    return big.resize(size, Image.Resampling.LANCZOS)


def pixel_size(widget, size):
    """Font size for plain tk text (canvas, ttk DateEntry). CustomTkinter multiplies its font sizes
    by the screen scaling, tk does not; a negative size means pixels, so both end up equally big."""
    return -round(size * scale_of(widget))


def type_key(room):
    """'Double' -> 'double', the file name of the room type photo."""
    return "".join(ch for ch in str(room.name).lower() if ch.isalnum()) or f"room_{room.id}"


class DirectScrollableFrame(ctk.CTkScrollableFrame):
    def bind_all(self, sequence=None, func=None, add=None):
        if (
            sys.platform.startswith("win")
            and sequence == "<MouseWheel>"
            and getattr(func, "__func__", None) is ctk.CTkScrollableFrame._mouse_wheel_all
        ):
            return None
        return super().bind_all(sequence, func, add)


class CustomerPanel(ctk.CTkFrame):
    """One scrolling page: navigation, hero with booking bar, room types, map of hotels,
    guest reviews, reservation lookup, footer. Prices and photos follow the chosen hotel (branch)."""

    def __init__(self, parent_window, app):
        super().__init__(master=parent_window, fg_color=theme.BG)
        self.parent_window = parent_window
        self.app = app
        self.hotel = app.hotel
        self.branches = self.hotel.load_branches()
        self.branches_by_id = {branch.id: branch for branch in self.branches}
        self.branch = self.hotel.get_branch(DEFAULT_BRANCH_ID)
        self._show_all = False
        self._room_images_cache = {}
        self._room_cards = []
        self._story_cards = []
        self._room_columns = 0
        self._story_columns = 0
        self._jobs = {}  # delayed redraws, one per name
        self._scroll_bindings = []
        self._pending_scroll_delta = 0.0
        self._scroll_animation_id = None
        self._scroll_position = None  # where the page is during the animation, in pixels
        self._scroll_target = None
        self._last_scroll_frame_at = 0.0
        self._last_touchpad_scroll_at = None
        self._scroll_spy_after_id = None
        self._scroll_spy_fraction = 0.0
        self._nav_links = {}
        self._nav_sections = {}
        self._active_nav_key = "home"
        self._hero_photo = self._load_hero_photo()
        self._hero_image = None  # Tkinter forgets images that are not referenced
        self._map_photo = Image.open(WORLD_MAP).convert("RGBA") if WORLD_MAP.exists() else None
        self._map_image = None
        self._pin_images = {}
        self._gmaps = gmaps.GoogleMapsTileProvider()
        self._map_zoom = 2
        self._map_center_lat = 40.0
        self._map_center_lon = 56.0
        self._map_layer = "roadmap"
        self._map_drag_start = None
        self._map_drag_moved = False

        ctk.set_appearance_mode("dark")
        self._setup_date_style()

        self.create_nav()
        self.page = DirectScrollableFrame(
            master=self,
            fg_color=theme.BG,
            corner_radius=0,
            scrollbar_button_color=theme.FIELD,
            scrollbar_button_hover_color=theme.MUTED
        )
        self.page._parent_canvas.configure(yscrollcommand=self._on_page_yview)
        self.page.pack(fill="both", expand=True)
        if sys.platform.startswith("win"):
            self._scroll_bindings.append((
                "<MouseWheel>",
                self.page.bind_all("<MouseWheel>", self._on_page_mousewheel, add="+"),
            ))
            try:
                self._scroll_bindings.append((
                    "<TouchpadScroll>",
                    self.page.bind_all(
                        "<TouchpadScroll>",
                        lambda event: self._on_page_mousewheel(event, touchpad=True),
                        add="+",
                    ),
                ))
            except tk.TclError:
                pass

        self.create_hero()
        self.create_rooms_section()
        self.create_map_section()
        self.create_testimonials_section()
        self.create_manage_section()
        self.create_footer()

        self._nav_sections = {
            "home": self.hero_section,
            "rooms": self.rooms_section,
            "destinations": self.map_section,
            "reviews": self.testimonials_section,
            "reservation": self.manage_section,
        }
        # sections whose side padding follows the window width (content is centered, max 1140 px)
        self.sections = [
            self.nav_inner, self.hero_section, self.rooms_section, self.map_section,
            self.testimonials_section, self.manage_section, self.footer_inner, self.footer_bar
        ]
        # the scrollable area gets its real width after the window is shown; "+" keeps CTk's own handler
        self.page.bind("<Configure>", lambda event: self._schedule("layout", 60, self._apply_layout), add="+")

        self._show_branch_details()
        self.check_availability()

    # ---------- small helpers ----------

    def _schedule(self, name, delay, function):
        """Run function after a short pause; <Configure> fires many times while the window is resized."""
        if self._jobs.get(name):
            self.after_cancel(self._jobs[name])

        def run():
            self._jobs[name] = None
            if self.winfo_exists():  # the page may be closed before a delayed call runs
                function()

        self._jobs[name] = self.after(delay, run)

    def destroy(self):
        for sequence, binding_id in self._scroll_bindings:
            if binding_id:
                self._root()._unbind(("bind", "all", sequence), binding_id)
        self._scroll_bindings.clear()
        self._cancel_pending_scroll()
        super().destroy()

    def _section_header(self, parent, caption, title, subtitle=""):
        label(parent, text=caption, size=theme.TEXT_SMALL, color=theme.GOLD, serif=True).pack()
        label(parent, text=title, size=theme.TEXT_SECTION, serif=True).pack(pady=(6, 0))
        subtitle_label = label(parent, text=subtitle, size=theme.TEXT_LEAD, color=theme.MUTED)
        subtitle_label.pack(pady=(8, 0))
        return subtitle_label

    def _link(self, parent, link_text, command, size=theme.TEXT_LEAD):
        link = label(parent, text=link_text, size=size, color=theme.MUTED, cursor="hand2")
        link.bind("<Enter>", lambda event: link.configure(text_color=theme.GOLD))
        link.bind("<Leave>", lambda event: link.configure(text_color=theme.MUTED))
        link.bind("<Button-1>", lambda event: command())
        return link

    def _nav_link(self, parent, key, link_text, command, size=14):
        link = label(
            parent,
            text=link_text,
            size=size,
            color=theme.MUTED,
            cursor="hand2",
            fg_color="transparent",
            corner_radius=5,
            padx=4,
            pady=2,
        )
        link.bind(
            "<Enter>",
            lambda _event: self._set_nav_link_hover(key, hovered=True),
        )
        link.bind(
            "<Leave>",
            lambda _event: self._set_nav_link_hover(key, hovered=False),
        )
        link.bind("<Button-1>", lambda _event: command())
        self._nav_links[key] = link
        return link

    def _set_nav_link_hover(self, key, hovered):
        if key != self._active_nav_key:
            self._nav_links[key].configure(
                text_color=theme.GOLD if hovered else theme.MUTED
            )

    def _set_active_nav_link(self, key):
        self._active_nav_key = key
        for link_key, link in self._nav_links.items():
            active = link_key == key
            link.configure(
                text_color=theme.GOLD if active else theme.MUTED,
                fg_color=theme.FIELD if active else "transparent",
            )

    def _on_page_yview(self, first, last):
        self.page._scrollbar.set(first, last)
        self._scroll_spy_fraction = float(first)
        if self._scroll_spy_after_id is None:
            self._scroll_spy_after_id = self.page._parent_canvas.after(
                SCROLL_SPY_INTERVAL_MS, self._update_nav_scroll_spy
            )

    def _update_nav_scroll_spy(self):
        self._scroll_spy_after_id = None
        if not self._nav_sections:
            return

        canvas = self.page._parent_canvas
        region = canvas.bbox("all")
        if region is None:
            return

        content_height = region[3] - region[1]
        marker_y = (
            self._scroll_spy_fraction * content_height
            + canvas.winfo_height() * 0.15
        )
        active_key = "home"
        for key, section in self._nav_sections.items():
            if section.winfo_y() > marker_y:
                break
            active_key = key
        self._set_active_nav_link(active_key)

    def _set_selected(self, button_widget, selected):
        """Gold fill for the selected pill button, gold outline for the others."""
        if selected:
            button_widget.configure(fg_color=theme.GOLD, hover_color=theme.GOLD_HOVER, text_color=theme.BG)
        else:
            button_widget.configure(fg_color="transparent", hover_color=theme.FIELD, text_color=theme.WHITE)

    def _pill(self, parent, pill_text, command, width=130):
        return button(parent, text=pill_text, width=width, height=38, corner_radius=19, size=theme.TEXT_BODY,
                      border_width=1, border_color=theme.GOLD, command=command)

    def scroll_to(self, section):
        self._cancel_pending_scroll()
        for key, nav_section in self._nav_sections.items():
            if nav_section is section:
                self._set_active_nav_link(key)
                break
        self.page.update_idletasks()
        total_height = self.page.winfo_height()
        if total_height > 0:
            # _parent_canvas is the canvas CTkScrollableFrame scrolls; it has no public scroll method
            self.page._parent_canvas.yview_moveto(section.winfo_y() / total_height)

    def _cancel_pending_scroll(self):
        if self._scroll_spy_after_id is not None:
            self.page._parent_canvas.after_cancel(self._scroll_spy_after_id)
            self._scroll_spy_after_id = None
        self._stop_scroll_animation()

    def _stop_scroll_animation(self):
        if self._scroll_animation_id is not None:
            self.page._parent_canvas.after_cancel(self._scroll_animation_id)
            self._scroll_animation_id = None
        self._pending_scroll_delta = 0.0
        self._scroll_position = None
        self._scroll_target = None

    def _on_page_mousewheel(self, event, touchpad=False):
        if not self.page._check_if_valid_scroll(event.widget):
            return

        if touchpad:
            delta_y = getattr(event, "dy", None)
            if delta_y is None:
                delta_y = int(event.delta) & 0xFFFF
                if delta_y >= 0x8000:
                    delta_y -= 0x10000
            delta = float(delta_y)
            if delta == 0:
                return "break"
            self._last_touchpad_scroll_at = time.monotonic()
        else:
            if (
                self._last_touchpad_scroll_at is not None
                and time.monotonic() - self._last_touchpad_scroll_at
                < WHEEL_DEDUP_SECONDS
            ):
                return "break"
            delta = float(event.delta)
            if delta == 0:
                return "break"

        # the handler only collects the distance; the animation frames move the page
        delta = min(max(delta, -MAX_WHEEL_STEP), MAX_WHEEL_STEP)
        self._pending_scroll_delta += delta
        if self._scroll_animation_id is None:
            self._last_scroll_frame_at = time.monotonic()
            self._scroll_animation_id = self.page._parent_canvas.after(
                SCROLL_FRAME_MS, self._animate_page_scroll
            )
        return "break"

    def _animate_page_scroll(self):
        self._scroll_animation_id = None
        canvas = self.page._parent_canvas
        region = canvas.bbox("all")
        if region is None:
            self._stop_scroll_animation()
            return

        content_height = region[3] - region[1]
        max_offset = max(0, content_height - canvas.winfo_height())
        if content_height <= 0 or max_offset == 0:
            self._stop_scroll_animation()
            return

        actual_y = canvas.yview()[0] * content_height
        # a new animation, or the page was moved by something else (scrollbar drag, keyboard)
        if self._scroll_position is None or abs(actual_y - self._scroll_position) > 1.5:
            self._scroll_position = actual_y
            self._scroll_target = actual_y

        self._scroll_target = min(
            max(self._scroll_target - self._pending_scroll_delta, 0), max_offset
        )
        self._pending_scroll_delta = 0.0

        # frames take a different time to draw, so the step depends on the real time passed
        now = time.monotonic()
        elapsed_ms = (now - self._last_scroll_frame_at) * 1000
        self._last_scroll_frame_at = now
        remaining = self._scroll_target - self._scroll_position
        if abs(remaining) < 0.5:
            self._scroll_position = self._scroll_target
        else:
            self._scroll_position += remaining * (1 - 0.5 ** (elapsed_ms / SCROLL_HALF_LIFE_MS))

        canvas.yview_moveto(self._scroll_position / content_height)
        if self._scroll_position == self._scroll_target:
            self._scroll_position = None
            self._scroll_target = None
        else:
            self._scroll_animation_id = canvas.after(SCROLL_FRAME_MS, self._animate_page_scroll)

    # ---------- styles and images ----------

    def _setup_date_style(self):
        style = ttk.Style(self)
        # the default Windows theme ignores field colors; the admin Table uses "clam" as well
        style.theme_use("clam")
        style.configure(
            DATE_STYLE,
            fieldbackground=theme.FIELD,
            foreground=theme.WHITE,
            background=theme.GOLD,
            arrowcolor=theme.BG,
            bordercolor=theme.FIELD,
            lightcolor=theme.FIELD,
            darkcolor=theme.FIELD,
            insertcolor=theme.WHITE,
            selectbackground=theme.GOLD,
            selectforeground=theme.BG,
            arrowsize=int(14 * scale_of(self)),
            padding=(10, 2)
        )
        style.map(
            DATE_STYLE,
            fieldbackground=[("readonly", theme.FIELD)],
            background=[("pressed", theme.GOLD_HOVER), ("active", theme.GOLD_HOVER)],
            bordercolor=[("focus", theme.GOLD)],
            lightcolor=[("focus", theme.FIELD)],
            darkcolor=[("focus", theme.FIELD)]
        )

    def _date_entry(self, master, mindate, initial_date, width=16):
        picker = DateEntry(
            master=master,
            locale=i18n.date_locale(),
            style=DATE_STYLE,
            width=width,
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
            mindate=mindate,
            font=theme.body(pixel_size(self, theme.TEXT_BODY))
        )
        picker.set_date(initial_date)
        return picker

    def _branch_photo_path(self, name, fallback_dir=None):
        """Photo of the chosen hotel, or the shared one when this hotel has none (e.g. Sarajevo rooms)."""
        folders = [BRANCH_ASSETS_DIR / self.branch.id] + ([fallback_dir] if fallback_dir else [])
        for folder in folders:
            for ext in (".jpg", ".jpeg", ".png", ".webp"):
                candidate = folder / f"{name}{ext}"
                if candidate.exists():
                    return candidate
        return None

    def _load_hero_photo(self):
        path = self._branch_photo_path("hero") or (theme.WELCOME_BG if theme.WELCOME_BG.exists() else None)
        return Image.open(path).convert("RGB") if path else None

    def _get_room_image(self, room, size):
        path = self._branch_photo_path(type_key(room), fallback_dir=ASSETS_ROOMS_DIR)
        if path is None:
            return None
        cache_key = (path, size)
        if cache_key in self._room_images_cache:
            return self._room_images_cache[cache_key]

        try:
            # prepared at 2x size so the photo stays sharp on high resolution screens
            big_size = (size[0] * 2, size[1] * 2)
            with Image.open(path) as img:
                fitted = ImageOps.fit(img.convert("RGB"), big_size, method=Image.Resampling.LANCZOS)
            # only the top corners are rounded: the photo sits at the top of the card.
            # Corners are filled with the card color instead of transparency: Tk converts
            # transparent (RGBA) images very slowly.
            card = Image.new("RGB", big_size, theme.PANEL)
            card.paste(fitted, (0, 0), rounded_mask(big_size, 32, corners=(True, True, False, False)))
            ctk_img = ctk.CTkImage(light_image=card, dark_image=card, size=size)
            self._room_images_cache[cache_key] = ctk_img
            return ctk_img
        except Exception:
            return None

    def _circle_image(self, master, size, color, icon=False, halo=False):
        """Smooth gold circle for canvas items: the search button, map pins.
        A CTkButton cannot be this round: it keeps padding equal to its corner radius."""
        big = size * 4  # drawn big and scaled down, so the edge is smooth
        picture = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        draw = ImageDraw.Draw(picture)
        if halo:  # selected map pin: transparent ring around a small dot
            draw.ellipse((0, 0, big - 1, big - 1), fill=color + "55")
            draw.ellipse((0.3 * big, 0.3 * big, 0.7 * big, 0.7 * big), fill=color, outline=theme.BG, width=big // 16)
        else:
            draw.ellipse((0, 0, big - 1, big - 1), fill=color, outline=theme.BG if not icon else None,
                         width=0 if icon else big // 8)
        if icon:  # magnifier
            draw.ellipse((0.32 * big, 0.32 * big, 0.56 * big, 0.56 * big), outline=theme.BG, width=int(0.045 * big))
            draw.line((0.53 * big, 0.53 * big, 0.68 * big, 0.68 * big), fill=theme.BG, width=int(0.06 * big))
        return ImageTk.PhotoImage(picture.resize((size, size), Image.Resampling.LANCZOS), master=master)

    # ---------- navigation ----------

    def create_nav(self):
        nav = ctk.CTkFrame(master=self, fg_color=theme.BG, corner_radius=0)
        nav.pack(fill="x")

        self.nav_inner = ctk.CTkFrame(master=nav, fg_color="transparent")
        self.nav_inner.pack(fill="x", padx=SIDE_PADDING, pady=(18, 14))

        label(self.nav_inner, text="LoftHouse", size=24, color=theme.GOLD, serif=True).pack(side="left")
        label(self.nav_inner, text=i18n.t("brand_subtitle"), size=theme.TEXT_SMALL, color=theme.MUTED).pack(
            side="left", padx=12, pady=(6, 0))

        create_lang_currency_bar(self.nav_inner, on_change=self.app.refresh_current_page).pack(
            side="right", padx=(18, 0)
        )

        self.admin_nav_button = ctk.CTkButton(
            self.nav_inner,
            text=i18n.t("nav_admin", "Admin"),
            command=lambda: self.app.show("admin"),
            width=92,
            height=34,
            corner_radius=17,
            fg_color="transparent",
            hover_color=theme.FIELD,
            text_color=theme.GOLD,
            border_width=1,
            border_color=theme.GOLD,
            font=theme.body(14, "bold"),
        )
        self.admin_nav_button.pack(side="right", padx=(18, 0))

        links = [
            ("reservation", i18n.t("nav_my_res", "My Reservation"), lambda: self.scroll_to(self.manage_section)),
            ("reviews", i18n.t("nav_reviews", "Reviews & Support"), lambda: self.scroll_to(self.testimonials_section)),
            ("destinations", i18n.t("nav_destinations", "Destinations"), lambda: self.scroll_to(self.map_section)),
            ("rooms", i18n.t("nav_rooms", "Rooms"), lambda: self.scroll_to(self.rooms_section)),
            ("home", i18n.t("nav_home", "Home"), self.go_to_home),
        ]
        for key, link_text, command in links:  # packed from the right, so the list is reversed
            self._nav_link(
                self.nav_inner, key, link_text, command, size=14
            ).pack(side="right", padx=(18, 0))
        self._set_active_nav_link("home")

    # ---------- hotel (branch) choice ----------

    def set_branch(self, branch_id, focus_map: bool = False):
        """Switch the whole page to another hotel: photos, currency, free rooms, contacts."""
        self.branch = self.branches_by_id.get(branch_id, self.branch)
        if focus_map or self._map_zoom >= 5:
            self._map_center_lat = self.branch.latitude
            self._map_center_lon = self.branch.longitude
            if focus_map and self._map_zoom < 14:
                self._map_zoom = 15
        self._hero_photo = self._load_hero_photo()
        self._show_branch_details()
        self._schedule("hero", 10, self._draw_hero)
        self._schedule("map", 10, self._draw_map)
        if self._show_all:
            self.show_all_rooms()
        else:
            self.check_availability()

    def _on_location_selected(self, city):
        for branch in self.branches:
            if branch.city == city:
                self.set_branch(branch.id)
                return

    def _show_branch_details(self):
        """Texts that name the chosen hotel outside the canvases."""
        branch = self.branch
        self.location_menu.set(branch.city)
        for branch_id, chip in self.branch_chips.items():
            self._set_selected(chip, branch_id == branch.id)
        self.map_details.configure(
            text=i18n.tf(
                "branch_map_details",
                city=branch.city,
                country=branch.country,
                address=branch.address,
                phone=branch.phone,
                currency=branch.currency,
            )
        )
        self.view_rooms_button.configure(text=i18n.tf("view_rooms_branch", city=branch.city))
        self.footer_address.configure(text=branch.address)
        self.footer_phone.configure(text=branch.phone)

    # ---------- hero with the booking bar ----------

    def create_hero(self):
        self.hero_section = ctk.CTkFrame(master=self.page, fg_color="transparent")
        self.hero_section.pack(fill="x", padx=SIDE_PADDING, pady=(4, 0))

        scale = scale_of(self)
        # extra height below the photo: the booking bar hangs over the bottom edge, plus room for its shadow
        self.hero = tk.Canvas(
            self.hero_section,
            background=theme.BG,
            highlightthickness=0,
            height=int((HERO_HEIGHT + BAR_HEIGHT / 2 + 48) * scale)
        )
        self.hero.pack(fill="x")
        self.hero.bind("<Configure>", lambda event: self._schedule("hero", 30, self._draw_hero))

        today = datetime.date.today()
        tomorrow = today + datetime.timedelta(days=1)
        menu_options = dict(
            height=42,  # must be set here: CTkOptionMenu sizes its text area from the initial height
            corner_radius=10,
            fg_color=theme.FIELD,
            button_color=theme.GOLD,
            button_hover_color=theme.GOLD_HOVER,
            text_color=theme.WHITE,
            dropdown_fg_color=theme.PANEL,
            dropdown_hover_color=theme.FIELD,
            dropdown_text_color=theme.WHITE,
            font=theme.body(theme.TEXT_BODY),
            dropdown_font=theme.body(theme.TEXT_BODY)
        )

        # the bar's widgets live on the canvas and are positioned in _draw_hero
        self.location_menu = ctk.CTkOptionMenu(
            master=self.hero,
            values=[branch.city for branch in self.branches],
            command=self._on_location_selected,
            **menu_options
        )
        self.checkin_entry = self._date_entry(self.hero, today, today)
        self.checkin_entry.bind("<<DateEntrySelected>>", self.on_checkin_selected)
        self.checkout_entry = self._date_entry(self.hero, tomorrow, tomorrow)

        rooms = self.hotel.load_rooms()
        max_capacity = max((r.capacity for r in rooms), default=4)
        guest_options = [str(i) for i in range(1, max(1, max_capacity) + 1)]
        self.guests_menu = ctk.CTkOptionMenu(master=self.hero, values=guest_options, **menu_options)
        self.guests_menu.set("2" if "2" in guest_options else guest_options[0])

        # the round search button is drawn on the canvas, see _draw_hero
        self._search_images = {}
        self.hero.tag_bind("search", "<Enter>", lambda event: self._hover_search(True))
        self.hero.tag_bind("search", "<Leave>", lambda event: self._hover_search(False))
        self.hero.tag_bind("search", "<Button-1>", lambda event: self._on_search_clicked())

    def _hero_background(self, width, height, bar_box):
        """Photo with a dark gradient and rounded corners, and a frosted glass booking bar."""
        scale = scale_of(self)
        hero_height = int(HERO_HEIGHT * scale)
        picture = Image.new("RGB", (width, height), theme.BG)

        if self._hero_photo:
            photo = ImageOps.fit(self._hero_photo, (width, hero_height))
            # the same idea as the reference's linear-gradient: dark on the left for the text, clear on the right
            gradient = Image.linear_gradient("L").rotate(90).resize((width, hero_height))
            gradient = gradient.point(lambda value: int(235 - value * 0.8))
            photo = Image.composite(Image.new("RGB", photo.size, theme.BG), photo, gradient)
        else:
            photo = Image.new("RGB", (width, hero_height), theme.PANEL)
        picture.paste(photo, (0, 0), rounded_mask(photo.size, int(32 * scale)))

        # soft shadow under the bar
        shadow = Image.new("L", (width, height), 0)
        x0, y0, x1, y1 = bar_box
        offset = int(10 * scale)
        ImageDraw.Draw(shadow).rounded_rectangle((x0, y0 + offset, x1, y1 + offset), radius=int(24 * scale), fill=150)
        shadow = shadow.filter(ImageFilter.GaussianBlur(int(16 * scale)))
        picture = Image.composite(Image.new("RGB", picture.size, "#000000"), picture, shadow)

        # frosted glass: blurred background mixed with the panel color
        glass = picture.crop(bar_box).filter(ImageFilter.GaussianBlur(int(14 * scale)))
        glass = Image.blend(glass, Image.new("RGB", glass.size, theme.PANEL), 0.82)
        picture.paste(glass, (x0, y0), rounded_mask(glass.size, int(24 * scale)))
        ImageDraw.Draw(picture).rounded_rectangle(
            bar_box, radius=int(24 * scale), outline=theme.FIELD, width=max(1, int(scale))
        )
        return picture

    def _draw_hero(self):
        canvas = self.hero
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 200:
            return
        scale = scale_of(self)
        branch = self.branch

        bar_x0 = int(BAR_MARGIN * scale)
        bar_x1 = width - bar_x0
        bar_y0 = int((HERO_HEIGHT - BAR_HEIGHT / 2) * scale)
        bar_y1 = bar_y0 + int(BAR_HEIGHT * scale)

        background = self._hero_background(width, height, (bar_x0, bar_y0, bar_x1, bar_y1))
        # rounded widgets paint their corners with bg_color; take it from the glass so no square edges show
        glass_color = "#%02x%02x%02x" % background.getpixel(((bar_x0 + bar_x1) // 2, bar_y1 - int(20 * scale)))
        self.location_menu.configure(bg_color=glass_color)
        self.guests_menu.configure(bg_color=glass_color)

        self._hero_image = ImageTk.PhotoImage(background, master=canvas)
        canvas.delete("all")
        canvas.create_image(0, 0, image=self._hero_image, anchor="nw")

        left = 56 * scale
        is_tr = i18n.get_lang() == "tr"
        country_tr = {
            "russia": "Rusya",
            "germany": "Almanya",
            "bosnia": "Bosna-Hersek",
            "bosnia and herzegovina": "Bosna-Hersek",
            "bosnia & herzegovina": "Bosna-Hersek",
            "japan": "Japonya",
            "turkey": "Türkiye",
            "türkiye": "Türkiye",
        }
        country_display = (
            country_tr.get(branch.country.strip().lower(), branch.country)
            if is_tr
            else branch.country
        )
        country_upper = (
            country_display.replace("i", "İ").replace("ı", "I").upper()
            if is_tr
            else country_display.upper()
        )
        currency = i18n.get_currency() or branch.currency

        if is_tr:
            hero_heading = f"Şehrin Kalbinde Konaklayın\n{branch.city} Sizi Bekliyor"
            hero_subtitle = f"Tarihlerinizi seçin, boş oda bulun ve bir dakikada rezervasyon yapın. Fiyatlar: {currency}."
        else:
            hero_heading = f"Enjoy Your Stay in\nthe Heart of {branch.city}"
            hero_subtitle = f"Choose your dates, find a free room and book it in a minute. Prices in {currency}."

        text(canvas, left, 64 * scale, f"LOFTHOUSE   ·   {country_upper}", pixel_size(self, theme.TEXT_SMALL),
             color=theme.GOLD, anchor="w", weight="bold")
        heading = text(canvas, left, 84 * scale, hero_heading,
                       pixel_size(self, theme.TEXT_HERO), serif=True, anchor="nw")
        heading_bottom = canvas.bbox(heading)[3]
        text(canvas, left, heading_bottom + 14 * scale, hero_subtitle,
             pixel_size(self, theme.TEXT_LEAD), color=theme.MUTED, anchor="nw")

        # booking bar: four fields and a round search button
        padding = BAR_PADDING * scale
        button_size = int(SEARCH_BUTTON_SIZE * scale)
        self._search_images = {
            "normal": self._circle_image(canvas, button_size, theme.GOLD, icon=True),
            "hover": self._circle_image(canvas, button_size, theme.GOLD_HOVER, icon=True),
        }
        canvas.create_image(bar_x1 - padding, (bar_y0 + bar_y1) / 2, image=self._search_images["normal"],
                            anchor="e", tags="search")
        fields = [
            (i18n.t("booking_location"), self.location_menu, country_display),
            (i18n.t("booking_checkin"), self.checkin_entry, i18n.t("booking_checkin_hint")),
            (i18n.t("booking_checkout"), self.checkout_entry, i18n.t("booking_checkout_hint")),
            (i18n.t("booking_guests"), self.guests_menu, i18n.t("booking_guests_hint")),
        ]
        field_gap = 12 * scale
        fields_width = bar_x1 - bar_x0 - 2 * padding - button_size - 24 * scale
        group_width = (fields_width - (len(fields) - 1) * field_gap) / len(fields)
        for index, (caption, widget, hint) in enumerate(fields):
            x = bar_x0 + padding + index * (group_width + field_gap)
            field_width = group_width
            text(canvas, x, bar_y0 + 26 * scale, caption, pixel_size(self, theme.TEXT_SMALL),
                 color=theme.GOLD, serif=True, anchor="w")
            if isinstance(widget, ctk.CTkBaseClass):
                # CustomTkinter widgets draw themselves for their own size (logical pixels)
                widget.configure(width=field_width / scale)
                canvas.create_window(x, bar_y0 + 44 * scale, window=widget, anchor="nw")
            else:
                canvas.create_window(x, bar_y0 + 44 * scale, window=widget, anchor="nw",
                                     width=field_width, height=42 * scale)
            text(canvas, x, bar_y0 + 103 * scale, hint, pixel_size(self, theme.TEXT_SMALL),
                 color=theme.MUTED, anchor="w")

    def _hover_search(self, hovered):
        self.hero.itemconfigure("search", image=self._search_images["hover" if hovered else "normal"])
        self.hero.configure(cursor="hand2" if hovered else "")

    def _on_search_clicked(self):
        if self.check_availability():
            self.scroll_to(self.rooms_section)

    def on_checkin_selected(self, event):
        selected_checkin = self.checkin_entry.get_date()
        min_checkout = selected_checkin + datetime.timedelta(days=1)

        self.checkout_entry.configure(mindate=min_checkout)

        if self.checkout_entry.get_date() < min_checkout:
            self.checkout_entry.set_date(min_checkout)

    # ---------- rooms: one card per room type ----------

    def create_rooms_section(self):
        self.rooms_section = ctk.CTkFrame(master=self.page, fg_color="transparent")
        self.rooms_section.pack(fill="x", padx=SIDE_PADDING, pady=(56, 0))

        self.rooms_summary = self._section_header(
            self.rooms_section,
            i18n.t("stay_with_us"),
            i18n.t("our_rooms"),
        )

        filters = ctk.CTkFrame(master=self.rooms_section, fg_color="transparent")
        filters.pack(pady=(20, 0))
        self.available_button = self._pill(filters, "Available", self.check_availability)
        self.available_button.pack(side="left", padx=(0, 10))
        self.all_rooms_button = self._pill(filters, "All Rooms", self.show_all_rooms)
        self.all_rooms_button.pack(side="left")

        self.rooms_grid = ctk.CTkFrame(master=self.rooms_section, fg_color="transparent")
        self.rooms_grid.pack(pady=(24, 0))

    def _set_filter_mode(self, show_all):
        self._show_all = show_all
        self._set_selected(self.all_rooms_button, show_all)
        self._set_selected(self.available_button, not show_all)

    def _get_selected_guests(self) -> int:
        return int(self.guests_menu.get())

    def _get_dates(self):
        """Returns (checkin, checkout) or None after warning the user about wrong dates."""
        checkin = self.checkin_entry.get_date()
        checkout = self.checkout_entry.get_date()
        if checkout <= checkin:
            messagebox.showwarning(
                i18n.t("invalid_dates"),
                i18n.t("checkout_after_checkin"),
            )
            return None
        return checkin, checkout

    def _dates_text(self, checkin, checkout):
        nights = max(1, (checkout - checkin).days)
        checkin_date = f"{checkin.day:02d} {i18n.month_name(checkin.month, short=True)}"
        checkout_date = (
            f"{checkout.day:02d} {i18n.month_name(checkout.month, short=True)} "
            f"{checkout.year}"
        )
        return f"{checkin_date} – {checkout_date}  ·  {plural(nights, 'night')}"

    def check_availability(self):
        dates = self._get_dates()
        if dates is None:
            return False
        checkin, checkout = dates
        guests = self._get_selected_guests()

        room_types = [
            (room, free_count)
            for room, free_count in self.hotel.get_room_types_with_availability(checkin, checkout, self.branch.id)
            if room.capacity >= guests and free_count > 0
        ]
        self._set_filter_mode(show_all=False)
        self.rooms_summary.configure(
            text=i18n.tf(
                "available_rooms_summary",
                room_types=plural(len(room_types), "room type"),
                guest_count=plural(guests, "guest"),
                city=self.branch.city,
                dates=self._dates_text(checkin, checkout),
            )
        )
        self._render_room_cards(room_types, checkin, checkout)
        return True

    def show_all_rooms(self):
        dates = self._get_dates()
        if dates is None:
            return
        checkin, checkout = dates

        room_types = self.hotel.get_room_types_with_availability(checkin, checkout, self.branch.id)
        self._set_filter_mode(show_all=True)
        free_count = sum(count for _, count in room_types)
        self.rooms_summary.configure(
            text=i18n.tf(
                "all_rooms_summary",
                city=self.branch.city,
                free_count=plural(free_count, "room"),
                dates=self._dates_text(checkin, checkout),
            )
        )
        self._render_room_cards(room_types, checkin, checkout)

    def _render_room_cards(self, room_types, checkin, checkout):
        for widget in self.rooms_grid.winfo_children():
            widget.destroy()
        self._room_cards = []

        if not room_types:
            label(
                self.rooms_grid,
                text=i18n.t("no_matching_rooms"),
                size=theme.TEXT_LEAD,
                color=theme.MUTED,
                serif=True
            ).grid(row=0, column=0, pady=60)
            return

        nights = max(1, (checkout - checkin).days)
        for room, free_count in room_types:
            self._room_cards.append(self._create_room_card(room, free_count, checkin, checkout, nights))
        self._grid_cards(self._room_cards, self._room_columns or 4)

    def _grid_cards(self, cards, columns):
        # 4 cards look better as 2 + 2 than as 3 + 1
        if columns > 2 and len(cards) % columns == 1:
            columns -= 1
        for index, card in enumerate(cards):
            card.grid(row=index // columns, column=index % columns,
                      padx=CARD_GAP / 2, pady=CARD_GAP / 2, sticky="nsew")

    def _create_room_card(self, room, free_count, checkin, checkout, nights):
        available = free_count > 0
        card = ctk.CTkFrame(
            master=self.rooms_grid,
            fg_color=theme.PANEL,
            corner_radius=18,
            border_width=1,
            border_color=theme.GOLD if available else theme.FIELD
        )

        image_size = (CARD_WIDTH - 4, CARD_IMAGE_HEIGHT)
        room_img = self._get_room_image(room, image_size)
        if room_img is not None:
            ctk.CTkLabel(master=card, text="", image=room_img).pack(padx=2, pady=(2, 0))
        else:
            # keeps every card the same width even without a photo
            ctk.CTkFrame(master=card, width=image_size[0], height=image_size[1],
                         fg_color=theme.FIELD, corner_radius=16).pack(padx=2, pady=(2, 0))

        content = ctk.CTkFrame(master=card, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=18, pady=(14, 18))

        # packed first at the bottom, so price and button line up in cards of different heights
        bottom_row = ctk.CTkFrame(master=content, fg_color="transparent")
        bottom_row.pack(side="bottom", fill="x", pady=(14, 0))

        quote = self.hotel.calculate_stay_price(room.price, checkin, checkout)
        total_box = ctk.CTkFrame(master=bottom_row, fg_color="transparent")
        total_box.pack(side="left")
        label(total_box, text=i18n.tf("total_nights", nights=plural(nights, "night")), size=theme.TEXT_SMALL,
              color=theme.MUTED).pack(anchor="w")
        label(total_box, text=i18n.format_price(quote["total"], self.branch), size=theme.TEXT_LEAD,
              color=theme.GOLD, weight="bold").pack(anchor="w")

        if available:
            button(
                bottom_row,
                text=i18n.t("reserve", "Reserve"),
                width=104,
                height=38,
                corner_radius=19,
                size=theme.TEXT_BODY,
                kind="gold",
                command=lambda: self._open_booking_dialog(room, checkin, checkout)
            ).pack(side="right")
        else:
            sold_out = button(
                bottom_row,
                text=i18n.t("sold_out", "Sold Out"),
                width=104,
                height=38,
                corner_radius=19,
                size=theme.TEXT_BODY,
                kind="ghost",
                border_width=1,
                border_color=theme.RED,
                command=lambda: None
            )
            sold_out.configure(state="disabled", text_color_disabled=theme.RED)
            sold_out.pack(side="right")

        label(content, text=i18n.translate(room.name), size=theme.TEXT_TITLE, serif=True).pack(anchor="w")
        price_row = ctk.CTkFrame(master=content, fg_color="transparent")
        price_row.pack(anchor="w", pady=(4, 0))
        label(price_row, text=i18n.format_price(quote["avg_nightly"], self.branch), size=theme.TEXT_LEAD,
              color=theme.GOLD, weight="bold").pack(side="left")
        label(price_row, text=i18n.t("per_night", " / night"), size=theme.TEXT_SMALL, color=theme.MUTED).pack(side="left", pady=(3, 0))

        if quote["tags"]:
            label(
                content,
                text=pricing_svc.format_pricing_tags(quote["tags"]),
                size=10,
                color=theme.GOLD,
                weight="bold"
            ).pack(anchor="w", pady=(2, 0))

        availability = (
            i18n.tf("remaining_rooms", count=free_count)
            if available
            else i18n.t("fully_booked")
        )
        label(
            content,
            text=i18n.tf(
                "guest_capacity_availability",
                capacity=room.capacity,
                availability=availability,
            ),
            size=theme.TEXT_SMALL,
            color=theme.MUTED
        ).pack(anchor="w", pady=(6, 0))

        label(
            content,
            text=i18n.translate(room.description),
            size=theme.TEXT_BODY,
            wraplength=CARD_WIDTH - 40,
            justify="left"
        ).pack(anchor="w", pady=(10, 0))
        return card

    # ---------- map of hotels (Google Maps integrated + zoom/pan) ----------

    def create_map_section(self):
        self.map_section = ctk.CTkFrame(master=self.page, fg_color="transparent")
        self.map_section.pack(fill="x", padx=SIDE_PADDING, pady=(88, 0))

        self._section_header(
            self.map_section,
            i18n.t("our_destinations"),
            i18n.t("around_world"),
            i18n.t("map_help"),
        )

        panel = ctk.CTkFrame(master=self.map_section, fg_color=theme.PANEL, corner_radius=28,
                             border_width=1, border_color=theme.FIELD)
        panel.pack(fill="x", pady=(28, 0))

        # Üst kontrol çubuğu: Katman seçimi (Harita / Uydu / Hibrit) + Zoom (+/-) + Odakla / Dünya
        controls = ctk.CTkFrame(master=panel, fg_color="transparent")
        controls.pack(fill="x", padx=28, pady=(20, 10))

        self.map_layer_seg = ctk.CTkSegmentedButton(
            controls,
            values=[
                i18n.t("map_road"),
                i18n.t("map_satellite"),
                i18n.t("map_hybrid"),
            ],
            selected_color=theme.GOLD,
            selected_hover_color=theme.GOLD_HOVER,
            unselected_color=theme.FIELD,
            unselected_hover_color="#3A414D",
            text_color=theme.WHITE,
            font=theme.body(12, "bold"),
            command=self._on_map_layer_change,
        )
        self.map_layer_seg.set(i18n.t("map_road"))
        self.map_layer_seg.pack(side="left")

        right_ctrl = ctk.CTkFrame(master=controls, fg_color="transparent")
        right_ctrl.pack(side="right")

        button(
            right_ctrl, text="−", width=36, height=32, corner_radius=16, size=16,
            kind="ghost", border_width=1, border_color=theme.GOLD,
            command=lambda: self.zoom_map(-1)
        ).pack(side="left", padx=(0, 4))

        self.map_zoom_label = label(
            right_ctrl,
            text=i18n.tf("map_zoom", zoom=self._map_zoom),
            size=12,
            color=theme.GOLD,
            weight="bold",
        )
        self.map_zoom_label.pack(side="left", padx=6)

        button(
            right_ctrl, text="+", width=36, height=32, corner_radius=16, size=16,
            kind="ghost", border_width=1, border_color=theme.GOLD,
            command=lambda: self.zoom_map(1)
        ).pack(side="left", padx=(4, 12))

        button(
            right_ctrl, text=i18n.t("focus_branch"), width=148, height=32, corner_radius=16, size=12,
            kind="gold", command=self.focus_branch_on_map
        ).pack(side="left", padx=(0, 6))

        button(
            right_ctrl, text=i18n.t("world"), width=96, height=32, corner_radius=16, size=12,
            kind="ghost", border_width=1, border_color=theme.GOLD,
            command=self.reset_world_map
        ).pack(side="left")

        self.map_canvas = tk.Canvas(panel, background="#1B222C", highlightthickness=1, highlightbackground=theme.FIELD, height=440)
        self.map_canvas.pack(fill="x", padx=28, pady=(0, 14))
        self.map_canvas.bind("<Configure>", lambda event: self._schedule("map", 40, self._draw_map))
        self.map_canvas.bind("<ButtonPress-1>", self._on_map_drag_start)
        self.map_canvas.bind("<B1-Motion>", self._on_map_drag_move)
        self.map_canvas.bind("<ButtonRelease-1>", self._on_map_drag_end)
        self.map_canvas.bind("<Double-Button-1>", self._on_map_double_click)
        self.map_canvas.bind("<Control-MouseWheel>", self._on_map_wheel)
        self.map_canvas.bind("<Command-MouseWheel>", self._on_map_wheel)

        chips = ctk.CTkFrame(master=panel, fg_color="transparent")
        chips.pack(pady=(4, 0))
        self.branch_chips = {}
        for branch in self.branches:
            chip = self._pill(
                chips, branch.city,
                lambda branch_id=branch.id: self.set_branch(branch_id, focus_map=True),
                width=142,
            )
            chip.pack(side="left", padx=5)
            self.branch_chips[branch.id] = chip

        self.map_details = label(panel, text="", size=theme.TEXT_BODY, color=theme.MUTED)
        self.map_details.pack(pady=(14, 0))

        action_row = ctk.CTkFrame(master=panel, fg_color="transparent")
        action_row.pack(pady=(14, 28))

        self.view_rooms_button = button(
            action_row, text="", width=220, height=42, corner_radius=21, size=theme.TEXT_BODY, kind="gold",
            command=lambda: self.scroll_to(self.rooms_section)
        )
        self.view_rooms_button.pack(side="left", padx=6)

        button(
            action_row, text=i18n.t("open_google_maps"), width=190, height=42, corner_radius=21, size=theme.TEXT_BODY,
            kind="ghost", border_width=1, border_color=theme.GOLD,
            command=lambda: self.open_google_maps(directions=False)
        ).pack(side="left", padx=6)

        button(
            action_row, text=i18n.t("get_directions"), width=160, height=42, corner_radius=21, size=theme.TEXT_BODY,
            kind="ghost", border_width=1, border_color=theme.GOLD,
            command=lambda: self.open_google_maps(directions=True)
        ).pack(side="left", padx=6)

    def _on_map_layer_change(self, label_text: str):
        mapping = {
            i18n.t("map_road"): "roadmap",
            i18n.t("map_satellite"): "satellite",
            i18n.t("map_hybrid"): "hybrid",
        }
        self.set_map_layer(mapping.get(label_text, "roadmap"))

    def set_map_layer(self, layer: str):
        if layer not in gmaps.LAYERS:
            return
        self._map_layer = layer
        rev = {
            "roadmap": i18n.t("map_road"),
            "satellite": i18n.t("map_satellite"),
            "hybrid": i18n.t("map_hybrid"),
        }
        if hasattr(self, "map_layer_seg"):
            self.map_layer_seg.set(rev.get(layer, i18n.t("map_road")))
        self._draw_map()

    def zoom_map(self, delta: int):
        new_zoom = max(gmaps.MIN_ZOOM, min(gmaps.MAX_ZOOM, self._map_zoom + int(delta)))
        if new_zoom == self._map_zoom:
            return
        # Dünya görünümünden ilk kez yakınlaştırırken aktif şubeye odaklan
        if self._map_zoom <= 3 and delta > 0:
            self._map_center_lat = self.branch.latitude
            self._map_center_lon = self.branch.longitude
        self._map_zoom = new_zoom
        self._draw_map()

    def focus_branch_on_map(self, zoom: int = 15):
        self._map_center_lat = self.branch.latitude
        self._map_center_lon = self.branch.longitude
        self._map_zoom = max(gmaps.MIN_ZOOM, min(gmaps.MAX_ZOOM, zoom))
        self._draw_map()

    def reset_world_map(self):
        self._map_zoom = 2
        self._map_center_lat = 40.0
        self._map_center_lon = 56.0
        self._draw_map()

    def open_google_maps(self, directions: bool = False):
        gmaps.open_in_google_maps(self.branch, directions=directions)

    def _on_map_drag_start(self, event):
        self._map_drag_start = (event.x, event.y, self._map_center_lat, self._map_center_lon)
        self._map_drag_moved = False

    def _on_map_drag_move(self, event):
        if not self._map_drag_start:
            return
        sx, sy, start_lat, start_lon = self._map_drag_start
        dx = event.x - sx
        dy = event.y - sy
        if abs(dx) > 3 or abs(dy) > 3:
            self._map_drag_moved = True
        cx, cy = gmaps.latlon_to_world_px(start_lat, start_lon, self._map_zoom)
        new_lat, new_lon = gmaps.world_px_to_latlon(cx - dx, cy - dy, self._map_zoom)
        self._map_center_lat = new_lat
        self._map_center_lon = new_lon
        self._draw_map()

    def _on_map_drag_end(self, _event):
        self._map_drag_start = None

    def _on_map_double_click(self, event):
        width = self.map_canvas.winfo_width()
        height = self.map_canvas.winfo_height()
        if width < 100 or height < 100:
            return
        cx, cy = gmaps.latlon_to_world_px(self._map_center_lat, self._map_center_lon, self._map_zoom)
        click_lat, click_lon = gmaps.world_px_to_latlon(
            cx + (event.x - width / 2.0),
            cy + (event.y - height / 2.0),
            self._map_zoom,
        )
        self._map_center_lat = click_lat
        self._map_center_lon = click_lon
        self._map_zoom = min(gmaps.MAX_ZOOM, self._map_zoom + 2)
        self._draw_map()

    def _on_map_wheel(self, event):
        delta = 1 if event.delta > 0 else -1
        self.zoom_map(delta)
        return "break"

    def _on_pin_click(self, branch_id: str):
        if self._map_drag_moved:
            return
        self.set_branch(branch_id, focus_map=True)

    def _draw_map(self):
        canvas = self.map_canvas
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 200 or height < 150:
            return
        scale = scale_of(self)
        if hasattr(self, "map_zoom_label"):
            self.map_zoom_label.configure(text=i18n.tf("map_zoom", zoom=self._map_zoom))

        img, is_loading = self._gmaps.render_viewport(
            center_lat=self._map_center_lat,
            center_lon=self._map_center_lon,
            zoom=self._map_zoom,
            width=width,
            height=height,
            layer=self._map_layer,
            on_tile_ready=lambda: self.after(0, lambda: self._schedule("map", 35, self._draw_map)) if self.winfo_exists() else None,
        )
        self._map_image = ImageTk.PhotoImage(img, master=canvas)
        canvas.delete("all")
        canvas.create_image(0, 0, image=self._map_image, anchor="nw")

        pin_size, halo_size = int(16 * scale), int(42 * scale)
        self._pin_images = {
            "normal": self._circle_image(canvas, pin_size, theme.GOLD),
            "selected": self._circle_image(canvas, halo_size, theme.GOLD, halo=True),
        }
        for branch in self.branches:
            x, y = self._gmaps.branch_to_screen(
                branch.latitude, branch.longitude,
                self._map_center_lat, self._map_center_lon,
                self._map_zoom, width, height,
            )
            if -40 <= x <= width + 40 and -40 <= y <= height + 40:
                selected = branch.id == self.branch.id
                tag = f"pin:{branch.id}"
                canvas.create_image(x, y, image=self._pin_images["selected" if selected else "normal"], tags=(tag,))
                label_str = f"LoftHouse {branch.city}" if (selected and self._map_zoom >= 8) else branch.city
                # Koyu gölge + net etiket (uydu ve açık harita üzerinde okunabilir)
                text(canvas, x + 15 * scale, y + 1, label_str, pixel_size(self, theme.TEXT_BODY),
                     color="#000000", anchor="w", weight="bold", tags=(tag,))
                text(canvas, x + 14 * scale, y, label_str, pixel_size(self, theme.TEXT_BODY),
                     color=theme.GOLD if selected else "#FFFFFF", anchor="w", weight="bold", tags=(tag,))
                canvas.tag_bind(tag, "<Button-1>", lambda _e, bid=branch.id: self._on_pin_click(bid))
                canvas.tag_bind(tag, "<Enter>", lambda _e: canvas.configure(cursor="hand2"))
                canvas.tag_bind(tag, "<Leave>", lambda _e: canvas.configure(cursor=""))

        # Sağ alt Google Maps bilgi & koordinat şeridi
        status_key = "map_status_loading" if is_loading else "map_status_ready"
        status_txt = i18n.tf(
            status_key,
            latitude=self._map_center_lat,
            longitude=self._map_center_lon,
        )
        badge = canvas.create_rectangle(
            width - 390, height - 26, width - 8, height - 6,
            fill="#14181F", outline=theme.FIELD, width=1
        )
        canvas.create_text(
            width - 14, height - 16, text=status_txt, anchor="e",
            fill=theme.MUTED, font=theme.body(pixel_size(self, 10))
        )
        canvas.tag_raise(badge)
        canvas.tag_lower(badge)
        canvas.tag_raise(badge)
        # Metni rozetin üstüne al
        items = canvas.find_all()
        if len(items) >= 2:
            canvas.tag_raise(items[-1], badge)

    # ---------- testimonials ----------

    def create_testimonials_section(self):
        self.testimonials_section = ctk.CTkFrame(master=self.page, fg_color="transparent")
        self.testimonials_section.pack(fill="x", padx=SIDE_PADDING, pady=(88, 0))

        avg, cnt = self.hotel.average_rating()
        sub = (
            i18n.tf("guest_rating_summary", average=avg, count=cnt)
            if cnt
            else i18n.t("guest_stories_empty")
        )
        self._section_header(
            self.testimonials_section,
            i18n.t("guest_stories"),
            i18n.t("what_guests_say"),
            sub,
        )

        grid = ctk.CTkFrame(master=self.testimonials_section, fg_color="transparent")
        grid.pack(pady=(24, 0))
        saved_reviews = self.hotel.load_reviews()
        stories = [(name, city, quote, 5) for name, city, quote in TESTIMONIALS]
        for rv in reversed(saved_reviews[-3:]):
            b = self.branches_by_id.get(rv.get("branch"), self.branch)
            stories.insert(0, (
                rv.get("guest_name", "Guest"), b.city, rv.get("comment", ""), rv.get("rating", 5)
            ))
        for name, city, quote, rating in stories[:3]:
            card = ctk.CTkFrame(master=grid, fg_color=theme.PANEL, corner_radius=18,
                                border_width=1, border_color=theme.FIELD, width=STORY_WIDTH)
            initials = "".join(part[0] for part in name.replace(".", "").split())[:2] or "G"
            avatar = ctk.CTkFrame(master=card, width=64, height=64, corner_radius=32, fg_color=theme.GOLD)
            avatar.pack(pady=(28, 12))
            avatar.pack_propagate(False)
            ctk.CTkLabel(master=avatar, text=initials, fg_color="transparent", text_color=theme.BG,
                         font=theme.heading(theme.TEXT_TITLE)).place(relx=0.5, rely=0.5, anchor="center")
            label(card, text=f"{rating}/5", size=theme.TEXT_SMALL, color=theme.GOLD).pack()
            ctk.CTkLabel(master=card, text=f"“{i18n.translate(quote)}”", text_color=theme.WHITE, wraplength=STORY_WIDTH - 56,
                         justify="center", font=(theme.HEADING, theme.TEXT_LEAD, "italic")).pack(padx=28, pady=(12, 16))
            label(card, text=name, size=theme.TEXT_BODY, weight="bold").pack()
            label(
                card,
                text=i18n.tf("stayed_in_city", city=city),
                size=theme.TEXT_SMALL,
                color=theme.MUTED,
            ).pack(pady=(2, 28))
            self._story_cards.append(card)

        # Bizi Değerlendirin + 7/24 Müşteri Hizmetleri ikili kart
        forms_row = ctk.CTkFrame(master=self.testimonials_section, fg_color="transparent")
        forms_row.pack(fill="x", pady=(28, 0))
        forms_row.grid_columnconfigure((0, 1), weight=1, uniform="fb")

        # 1. Rate Us
        rate_card = ctk.CTkFrame(forms_row, fg_color=theme.PANEL, corner_radius=20, border_width=1, border_color=theme.FIELD)
        rate_card.grid(row=0, column=0, padx=(0, 12), sticky="nsew")
        label(rate_card, text=i18n.t("rate_us_title", "Bizi Değerlendirin"), size=18, color=theme.GOLD, serif=True).pack(anchor="w", padx=22, pady=(20, 10))
        rv_name = entry(rate_card, text="Adınız Soyadınız / Your Name", width=320, height=36)
        rv_name.pack(fill="x", padx=22, pady=(0, 8))
        rv_rating = ctk.CTkSegmentedButton(rate_card, values=["1", "2", "3", "4", "5"], selected_color=theme.GOLD, selected_hover_color=theme.GOLD_HOVER)
        rv_rating.set("5")
        rv_rating.pack(fill="x", padx=22, pady=(0, 8))
        rv_comment = entry(rate_card, text="Konaklamanız nasıldı? / Share your experience...", width=320, height=36)
        rv_comment.pack(fill="x", padx=22, pady=(0, 12))

        def submit_review():
            try:
                stars = int(rv_rating.get())
                self.hotel.add_review(rv_name.get(), stars, rv_comment.get(), branch_id=self.branch.id)
                messagebox.showinfo(
                    i18n.t("thanks"),
                    i18n.t("review_saved_message"),
                )
                self.app.refresh_current_page()
            except ValueError as err:
                messagebox.showwarning(i18n.t("missing_info"), i18n.translate(str(err)))

        button(rate_card, text=i18n.t("send_review", "Yorumu Gönder"), width=180, height=38, corner_radius=19, kind="gold", command=submit_review).pack(anchor="w", padx=22, pady=(0, 20))

        # 2. 24/7 Customer Support
        sup_card = ctk.CTkFrame(forms_row, fg_color=theme.PANEL, corner_radius=20, border_width=1, border_color=theme.FIELD)
        sup_card.grid(row=0, column=1, padx=(12, 0), sticky="nsew")
        label(sup_card, text=i18n.t("support_title", "7/24 Müşteri Hizmetleri"), size=18, color=theme.GOLD, serif=True).pack(anchor="w", padx=22, pady=(20, 10))
        sup_name = entry(sup_card, text="Adınız Soyadınız / Your Name", width=320, height=36)
        sup_name.pack(fill="x", padx=22, pady=(0, 8))
        sup_contact = entry(sup_card, text="E-posta veya Telefon / Email or Phone", width=320, height=36)
        sup_contact.pack(fill="x", padx=22, pady=(0, 8))
        sup_msg = entry(sup_card, text="Size nasıl yardımcı olabiliriz? / How can we help?", width=320, height=36)
        sup_msg.pack(fill="x", padx=22, pady=(0, 12))

        def submit_support():
            try:
                tk_obj = self.hotel.add_support_ticket(sup_name.get(), sup_contact.get(), f"Support ({self.branch.city})", sup_msg.get())
                messagebox.showinfo(
                    i18n.t("ticket_received"),
                    i18n.tf("ticket_created_message", ticket_id=tk_obj["id"]),
                )
                sup_name.delete(0, "end"); sup_contact.delete(0, "end"); sup_msg.delete(0, "end")
            except ValueError as err:
                messagebox.showwarning(i18n.t("missing_info"), i18n.translate(str(err)))

        button(sup_card, text=i18n.t("send_ticket", "Destek Talebi Gönder"), width=200, height=38, corner_radius=19, kind="gold", command=submit_support).pack(anchor="w", padx=22, pady=(0, 20))

    # ---------- dialogs ----------

    def _center_dialog(self, dialog, width: int, height: int):
        root = self.winfo_toplevel()
        dialog.transient(root)
        root.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - width) // 2
        y = root.winfo_rooty() + (root.winfo_height() - height) // 2
        dialog.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

    def _dialog_caption(self, parent, caption_text):
        label(parent, text=caption_text, size=theme.TEXT_SMALL, color=theme.GOLD, serif=True).pack(anchor="w", pady=(4, 2))

    def _open_booking_dialog(self, room, checkin, checkout):
        guests_count = self._get_selected_guests()
        branch = self.branch

        if guests_count > room.capacity:
            messagebox.showwarning(
                "Capacity Exceeded",
                i18n.tf(
                    "room_guest_limit",
                    room_id=room.id,
                    room=i18n.translate(room.name),
                    capacity=room.capacity,
                )
            )
            return

        quote = self.hotel.calculate_stay_price(room.price, checkin, checkout)
        nights = quote["nights"]
        total_price = quote["total"]

        dialog = ctk.CTkToplevel(self)
        dialog.title(i18n.t("reservation_dialog_title", "Complete Your Reservation"))
        dialog.configure(fg_color=theme.BG)
        dialog.resizable(False, False)
        self._center_dialog(dialog, 470, 580)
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
            text=i18n.tf(
                "reservation_room_branch",
                room=i18n.translate(room.name),
                city=branch.city,
            ),
            size=theme.TEXT_TITLE - 2,
            color=theme.GOLD,
            serif=True
        ).pack(anchor="w", padx=18, pady=(14, 4))

        label(
            summary,
            text=i18n.tf(
                "reservation_room_dates",
                room_id=room.id,
                checkin=checkin.isoformat(),
                checkout=checkout.isoformat(),
            ),
            size=theme.TEXT_BODY
        ).pack(anchor="w", padx=18)

        label(
            summary,
            text=i18n.tf(
                "reservation_guests_total",
                guests=guests_count,
                nights=plural(nights, "night"),
                price=i18n.format_price(total_price, branch),
            ),
            size=theme.TEXT_BODY,
            color=theme.GOLD,
            weight="bold"
        ).pack(anchor="w", padx=18, pady=(4, 2))

        label(
            summary,
            text=pricing_svc.format_pricing_tags(quote["tags"]),
            size=11,
            color=theme.MUTED,
        ).pack(anchor="w", padx=18, pady=(0, 12))

        form = ctk.CTkFrame(master=dialog, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=25)

        self._dialog_caption(form, "FULL NAME *")
        name_entry = entry(form, text="e.g. John Doe", width=420, height=38)
        name_entry.pack(fill="x", pady=(0, 10))

        self._dialog_caption(form, "EMAIL ADDRESS *")
        email_entry = entry(form, text="e.g. john@example.com", width=420, height=38)
        email_entry.pack(fill="x", pady=(0, 10))

        self._dialog_caption(form, "PHONE NUMBER *")
        phone_row = ctk.CTkFrame(form, fg_color="transparent")
        phone_row.pack(fill="x", pady=(0, 10))
        selected_phone_country = "BA +387"
        phone_country_popup = None
        phone_entry = entry(
            phone_row,
            text=PHONE_COUNTRY_DETAILS[selected_phone_country]["example"],
            width=280,
            height=38,
        )
        phone_entry.pack(side="right", fill="x", expand=True)
        refresh_phone = bind_number_input(
            phone_entry, lambda value: format_phone(value, selected_phone_country)
        )

        def phone_popup_is_open():
            return (
                phone_country_popup is not None
                and phone_country_popup.winfo_exists()
                and phone_country_popup.winfo_viewable()
            )

        def dismiss_phone_country_popup():
            if phone_popup_is_open():
                phone_country_popup.withdraw()

        def choose_phone_country(country_option):
            nonlocal selected_phone_country
            selected_phone_country = country_option
            phone_country_button.configure(text=f"{country_option} ▼")
            phone_entry.configure(
                placeholder_text=PHONE_COUNTRY_DETAILS[country_option]["example"]
            )
            refresh_phone()
            dismiss_phone_country_popup()
            phone_country_button.focus_set()

        def toggle_phone_country_popup():
            nonlocal phone_country_popup
            if phone_popup_is_open():
                dismiss_phone_country_popup()
                return

            if phone_country_popup is None or not phone_country_popup.winfo_exists():
                phone_country_popup = ctk.CTkToplevel(dialog)
                phone_country_popup.withdraw()
                phone_country_popup.overrideredirect(True)
                phone_country_popup.transient(dialog)
                phone_country_popup.configure(fg_color=theme.PANEL)
                country_list = ctk.CTkScrollableFrame(
                    phone_country_popup,
                    width=160,
                    height=230,
                    fg_color=theme.PANEL,
                    corner_radius=10,
                    border_width=1,
                    border_color=theme.FIELD,
                    scrollbar_fg_color=theme.PANEL,
                    scrollbar_button_color=theme.GOLD,
                    scrollbar_button_hover_color=theme.GOLD_HOVER,
                )
                country_list.pack(fill="both", expand=True)
                for country_option in PHONE_COUNTRY_OPTIONS:
                    button(
                        country_list,
                        text=country_option,
                        command=lambda option=country_option: choose_phone_country(option),
                        width=145,
                        height=32,
                        corner_radius=7,
                        size=theme.TEXT_BODY,
                        weight="normal",
                        kind="ghost",
                    ).pack(fill="x", padx=3, pady=1)
                phone_country_popup.bind(
                    "<Escape>",
                    lambda _event: dismiss_phone_country_popup(),
                )

            popup_width = 170
            popup_height = 240
            x = phone_country_button.winfo_rootx()
            y = phone_country_button.winfo_rooty() + phone_country_button.winfo_height()
            screen_width = phone_country_button.winfo_screenwidth()
            screen_height = phone_country_button.winfo_screenheight()
            if y + popup_height > screen_height:
                y = phone_country_button.winfo_rooty() - popup_height
            x = max(0, min(x, screen_width - popup_width))
            y = max(0, y)
            phone_country_popup.geometry(
                f"{popup_width}x{popup_height}+{x}+{y}"
            )
            phone_country_popup.deiconify()
            phone_country_popup.lift()
            phone_country_popup.focus_force()

        phone_country_button = ctk.CTkButton(
            phone_row,
            text=f"{selected_phone_country} ▼",
            command=toggle_phone_country_popup,
            width=130,
            height=38,
            corner_radius=10,
            fg_color=theme.PANEL,
            hover_color=theme.FIELD,
            text_color=theme.WHITE,
            font=theme.body(theme.TEXT_BODY),
            border_width=1,
            border_color=theme.FIELD,
        )
        phone_country_button.pack(side="left", padx=(0, 8))

        def dismiss_phone_popup_on_dialog_click(event):
            if phone_popup_is_open() and event.widget is not phone_country_button:
                dismiss_phone_country_popup()

        dialog.bind("<Button-1>", dismiss_phone_popup_on_dialog_click, add="+")

        def handle_booking_escape(_event=None):
            if phone_popup_is_open():
                dismiss_phone_country_popup()
                return "break"
            dialog.destroy()

        def submit_booking(event=None):
            guest_name = name_entry.get().strip()
            guest_email = email_entry.get().strip()
            local_phone = phone_entry.get().strip()

            if not guest_name or not guest_email or not local_phone:
                messagebox.showwarning(
                    i18n.t("missing_details"),
                    i18n.t("fill_contact_details"),
                    parent=dialog,
                )
                return

            phone_error = validate_local_phone_number(
                selected_phone_country,
                local_phone,
            )
            if phone_error:
                messagebox.showwarning(
                    i18n.t("invalid_phone"),
                    phone_error,
                    parent=dialog,
                )
                return

            guest_phone = combine_phone_number(selected_phone_country, local_phone)
            try:
                self.hotel.validate_guest_details(guest_name, guest_email, guest_phone)
            except ValueError as err:
                messagebox.showwarning(
                    i18n.t("invalid_reservation"),
                    i18n.translate(str(err)),
                    parent=dialog,
                )
                return

            dialog.grab_release()
            dialog.withdraw()

            def confirm_payment(payment_method, payment_status):
                try:
                    new_reservation = self.hotel.create_reservation(
                        room=room,
                        guest_name=guest_name,
                        guest_email=guest_email,
                        guest_phone=guest_phone,
                        checkin=checkin,
                        checkout=checkout,
                        guests_count=guests_count,
                        branch_id=branch.id,
                        payment_method=payment_method,
                        payment_status=payment_status,
                    )
                except ValueError as err:
                    messagebox.showwarning(
                        i18n.t("invalid_reservation"),
                        i18n.translate(str(err)),
                        parent=payment_dialog,
                    )
                    return False

                dialog.destroy()
                self.check_availability()
                self.lookup_entry.delete(0, "end")
                self.lookup_entry.insert(0, new_reservation.reservation_id)
                self.after(
                    0,
                    lambda: show_receipt_dialog(self, new_reservation, branch=branch),
                )
                return True

            payment_dialog = PaymentDialog(
                self.winfo_toplevel(),
                hotel_name=f"LoftHouse {branch.city}",
                room_name=i18n.translate(room.name),
                room_id=room.id,
                checkin=checkin.isoformat(),
                checkout=checkout.isoformat(),
                guests_count=guests_count,
                total=i18n.format_price(total_price, branch),
                on_confirm=confirm_payment,
                on_back=lambda: self._restore_booking_dialog(dialog, name_entry),
            )

        for field in (name_entry, email_entry, phone_entry):
            field.bind("<Return>", submit_booking)
        dialog.bind("<Escape>", handle_booking_escape)
        name_entry.focus_set()

        button(
            btn_row,
            text="Cancel",
            width=120,
            height=40,
            corner_radius=20,
            size=theme.TEXT_BODY,
            kind="ghost",
            border_width=1,
            border_color=theme.FIELD,
            command=dialog.destroy
        ).pack(side="left")

        button(
            btn_row,
            text=i18n.t("proceed_to_payment"),
            width=200,
            height=40,
            corner_radius=20,
            size=theme.TEXT_BODY,
            kind="gold",
            command=submit_booking
        ).pack(side="right")

    @staticmethod
    def _restore_booking_dialog(dialog, name_entry):
        dialog.deiconify()
        dialog.grab_set()
        name_entry.focus_set()

    # ---------- my reservation ----------

    def create_manage_section(self):
        self.manage_section = ctk.CTkFrame(master=self.page, fg_color="transparent")
        self.manage_section.pack(fill="x", padx=SIDE_PADDING, pady=(88, 0))

        panel = ctk.CTkFrame(
            master=self.manage_section,
            fg_color=theme.PANEL,
            corner_radius=28,
            border_width=1,
            border_color=theme.FIELD
        )
        panel.pack(fill="x")

        header = ctk.CTkFrame(master=panel, fg_color="transparent")
        header.pack(pady=(36, 0))
        self._section_header(
            header,
            i18n.t("my_reservation_title"),
            i18n.t("find_change_cancel"),
            i18n.t("reservation_lookup_help"),
        )

        search_row = ctk.CTkFrame(master=panel, fg_color="transparent")
        search_row.pack(pady=(24, 36))

        self.lookup_entry = entry(
            search_row,
            text="e.g. LH-7B3200 or john@example.com",
            width=380,
            height=46
        )
        self.lookup_entry.configure(corner_radius=23, font=theme.body(theme.TEXT_BODY))
        self.lookup_entry.pack(side="left", padx=(0, 12))
        self.lookup_entry.bind("<Return>", lambda e: self._search_reservations())

        button(
            search_row,
            text="Find Reservation",
            width=180,
            height=46,
            corner_radius=23,
            size=theme.TEXT_BODY,
            kind="gold",
            command=self._search_reservations
        ).pack(side="left")

        self.my_reservations_frame = ctk.CTkFrame(master=self.manage_section, fg_color="transparent")
        self.my_reservations_frame.pack(fill="x", pady=(8, 0))

    def _search_reservations(self):
        query = self.lookup_entry.get().strip()
        if not query:
            messagebox.showinfo(
                i18n.t("search_required"),
                i18n.t("enter_reservation_details"),
            )
            return

        matches = self.hotel.search_reservations(query)

        for widget in self.my_reservations_frame.winfo_children():
            widget.destroy()

        if not matches:
            label(
                self.my_reservations_frame,
                text=i18n.t("no_reservations_found"),
                size=theme.TEXT_LEAD,
                color=theme.MUTED,
                serif=True
            ).pack(pady=40)
            return

        for res in reversed(matches):
            self._create_reservation_card(res)

    def _create_reservation_card(self, res):
        is_active = res.status == "active"
        status_color = STATUS_COLORS.get(res.status, theme.MUTED)
        branch = self.branches_by_id.get(res.branch_id, self.branch)
        contact_detail = res.guest.email or res.guest.phone
        contact_text = f" ({contact_detail})" if contact_detail else ""

        card = ctk.CTkFrame(
            master=self.my_reservations_frame,
            fg_color=theme.PANEL,
            corner_radius=18,
            border_width=1,
            border_color=status_color
        )
        card.pack(fill="x", pady=8)

        left_col = ctk.CTkFrame(master=card, fg_color="transparent")
        left_col.pack(side="left", fill="both", expand=True, padx=24, pady=18)

        top_row = ctk.CTkFrame(master=left_col, fg_color="transparent")
        top_row.pack(anchor="w")

        label(top_row, text=res.reservation_id, size=theme.TEXT_TITLE - 2, color=theme.GOLD,
              weight="bold").pack(side="left")
        ctk.CTkLabel(
            master=top_row,
            text=i18n.status_label(res.status),
            fg_color=status_color,
            text_color=theme.BG,
            corner_radius=10,
            height=22,
            font=theme.body(theme.TEXT_SMALL - 1, "bold")
        ).pack(side="left", padx=12, ipadx=6)

        label(
            left_col,
            text=f"LoftHouse {branch.city}  ·  {i18n.t('room_label')} #{res.room_id}  ·  {i18n.translate(res.room_name)}",
            size=theme.TEXT_BODY
        ).pack(anchor="w", pady=(6, 2))

        label(
            left_col,
            text=f"{i18n.t('guest_label')}: {res.guest.full_name}{contact_text}   •   {i18n.t('guests_label')}: {res.guests_count}",
            size=theme.TEXT_BODY,
            color=theme.MUTED
        ).pack(anchor="w")

        label(
            left_col,
            text=f"{i18n.t('stay_label')}: {res.check_in}  →  {res.check_out}",
            size=theme.TEXT_BODY,
            color=theme.MUTED
        ).pack(anchor="w")

        right_col = ctk.CTkFrame(master=card, fg_color="transparent")
        right_col.pack(side="right", padx=24, pady=18)

        label(
            right_col,
            text=i18n.tf(
                "night_rate",
                nights=plural(res.nights, "night"),
                price=i18n.format_price(float(res.price_per_night), branch),
            ),
            size=theme.TEXT_BODY,
            color=theme.MUTED
        ).pack(anchor="e")

        label(
            right_col,
            text=f"{i18n.t('total_label')}: {i18n.format_price(float(res.total_price), branch)}",
            size=theme.TEXT_TITLE - 2,
            weight="bold"
        ).pack(anchor="e", pady=(2, 10))

        actions_row = ctk.CTkFrame(master=right_col, fg_color="transparent")
        actions_row.pack(anchor="e")

        button(
            actions_row,
            text=i18n.t("pdf_qr", "PDF / QR"),
            width=112,
            height=38,
            corner_radius=19,
            size=theme.TEXT_BODY,
            kind="gold",
            command=lambda r=res, b=branch: show_receipt_dialog(self, r, branch=b)
        ).pack(side="left", padx=(0, 8))

        if is_active:
            button(
                actions_row,
                text=i18n.t("edit_booking", "Edit Booking"),
                width=120,
                height=38,
                corner_radius=19,
                size=theme.TEXT_BODY,
                kind="ghost",
                border_width=1,
                border_color=theme.GOLD,
                command=lambda: self._open_edit_dialog(res)
            ).pack(side="left", padx=(0, 8))

            button(
                actions_row,
                text=i18n.t("cancel_booking", "Cancel Booking"),
                width=125,
                height=38,
                corner_radius=19,
                size=theme.TEXT_BODY,
                kind="danger",
                command=lambda: self._cancel_reservation(res.reservation_id)
            ).pack(side="left")

    def _open_edit_dialog(self, reservation):
        branch = self.branches_by_id.get(reservation.branch_id, self.branch)
        dialog = ctk.CTkToplevel(self)
        dialog.title(
            i18n.tf("reservation_edit_title", reservation_id=reservation.reservation_id)
        )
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
            text=f"{reservation.reservation_id}  —  LoftHouse {branch.city}",
            size=theme.TEXT_TITLE - 2,
            color=theme.GOLD,
            weight="bold"
        ).pack(anchor="w", padx=18, pady=(14, 4))

        label(
            summary,
            text=(
                f"{i18n.t('room_label')} #{reservation.room_id} "
                f"({i18n.translate(reservation.room_name)})   •   "
                f"{i18n.t('rate_label', 'Rate')}: "
                f"{i18n.format_price(reservation.price_per_night, branch)} "
                f"{i18n.t('per_night')}"
            ),
            size=theme.TEXT_BODY
        ).pack(anchor="w", padx=18)

        label(
            summary,
            text=f"{i18n.t('guest_label')}: {reservation.guest.full_name}",
            size=theme.TEXT_BODY,
            color=theme.MUTED
        ).pack(anchor="w", padx=18, pady=(2, 14))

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
        self._dialog_caption(in_col, "NEW CHECK-IN *")
        edit_checkin = self._date_entry(in_col, today, initial_in)
        edit_checkin.pack(anchor="w", ipady=6)

        out_col = ctk.CTkFrame(master=dates_row, fg_color="transparent")
        out_col.pack(side="left", expand=True, fill="x", padx=(8, 0))
        self._dialog_caption(out_col, "NEW CHECK-OUT *")
        edit_checkout = self._date_entry(out_col, min_initial_out, initial_out)
        edit_checkout.pack(anchor="w", ipady=6)

        def on_edit_checkin_selected(event):
            selected_in = edit_checkin.get_date()
            min_out = selected_in + datetime.timedelta(days=1)
            edit_checkout.configure(mindate=min_out)
            if edit_checkout.get_date() < min_out:
                edit_checkout.set_date(min_out)

        edit_checkin.bind("<<DateEntrySelected>>", on_edit_checkin_selected)

        self._dialog_caption(form, "EMAIL ADDRESS *")
        email_entry = entry(form, text="e.g. john@example.com", width=420, height=38)
        email_entry.insert(0, reservation.guest.email)
        email_entry.pack(fill="x", pady=(0, 10))

        self._dialog_caption(form, "PHONE NUMBER *")
        phone_entry = entry(form, text="e.g. +387 61 123 456", width=420, height=38)
        bind_number_input(phone_entry, format_phone)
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
                messagebox.showwarning(
                    i18n.t("cannot_update"),
                    i18n.translate(str(err)),
                    parent=dialog,
                )
                return

            dialog.destroy()
            messagebox.showinfo(
                i18n.t("reservation_updated"),
                i18n.tf(
                    "reservation_updated_message",
                    reservation_id=updated.reservation_id,
                    price=i18n.format_price(updated.total_price, branch),
                )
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
            size=theme.TEXT_BODY,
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
            size=theme.TEXT_BODY,
            kind="gold",
            command=save_changes
        ).pack(side="right")

    def _cancel_reservation(self, reservation_id):
        confirm = messagebox.askyesno(
            i18n.t("cancel_reservation"),
            i18n.tf("reservation_cancel_confirmation", reservation_id=reservation_id),
        )
        if not confirm:
            return

        self.hotel.cancel_reservation(reservation_id)
        messagebox.showinfo(
            i18n.t("cancelled"),
            i18n.tf("reservation_cancelled_message", reservation_id=reservation_id),
        )
        self.check_availability()
        if self.lookup_entry.get().strip():
            self._search_reservations()

    # ---------- footer ----------

    def create_footer(self):
        self.footer = ctk.CTkFrame(master=self.page, fg_color=theme.PANEL, corner_radius=0)
        self.footer.pack(fill="x", pady=(88, 0))

        self.footer_inner = ctk.CTkFrame(master=self.footer, fg_color="transparent")
        self.footer_inner.pack(fill="x", padx=SIDE_PADDING, pady=(48, 24))
        self.footer_inner.grid_columnconfigure(0, weight=2)
        self.footer_inner.grid_columnconfigure((1, 2), weight=1)

        about = ctk.CTkFrame(master=self.footer_inner, fg_color="transparent")
        about.grid(row=0, column=0, sticky="nw", padx=(0, 40))
        label(about, text="LoftHouse", size=22, color=theme.GOLD, serif=True).pack(anchor="w", pady=(0, 12))
        label(
            about,
            text="Boutique hotels in Saint Petersburg, Berlin, Sarajevo, Okinawa and Istanbul (Marmara Külliyesi). "
                 "Search free rooms by dates and guests, book in a minute and manage your reservation online.",
            size=theme.TEXT_BODY,
            color=theme.MUTED,
            wraplength=380,
            justify="left"
        ).pack(anchor="w")

        explore = ctk.CTkFrame(master=self.footer_inner, fg_color="transparent")
        explore.grid(row=0, column=1, sticky="nw")
        label(explore, text="Explore", size=theme.TEXT_LEAD, serif=True).pack(anchor="w", pady=(4, 12))
        for link_text, command in (
            ("Home", self.go_to_home),
            ("Rooms", lambda: self.scroll_to(self.rooms_section)),
            ("Destinations", lambda: self.scroll_to(self.map_section)),
            ("My Reservation", lambda: self.scroll_to(self.manage_section)),
        ):
            self._link(explore, link_text, command, size=theme.TEXT_BODY).pack(anchor="w", pady=(0, 8))

        contact = ctk.CTkFrame(master=self.footer_inner, fg_color="transparent")
        contact.grid(row=0, column=2, sticky="nw")
        label(contact, text="Contact", size=theme.TEXT_LEAD, serif=True).pack(anchor="w", pady=(4, 12))
        self.footer_address = label(contact, text="", size=theme.TEXT_BODY, color=theme.MUTED)
        self.footer_address.pack(anchor="w", pady=(0, 8))
        self.footer_phone = label(contact, text="", size=theme.TEXT_BODY, color=theme.MUTED)
        self.footer_phone.pack(anchor="w")

        self.footer_bar = ctk.CTkFrame(master=self.footer, fg_color="transparent")
        self.footer_bar.pack(fill="x", padx=SIDE_PADDING, pady=(0, 20))
        ctk.CTkFrame(master=self.footer_bar, fg_color=theme.FIELD, height=1, corner_radius=0).pack(fill="x", pady=(0, 14))
        label(
            self.footer_bar,
            text=i18n.tf("copyright", year=datetime.date.today().year),
            size=theme.TEXT_SMALL,
            color=theme.MUTED
        ).pack(anchor="e")

    # ---------- responsive layout ----------

    def _apply_layout(self):
        width = self.page.winfo_width() / scale_of(self)
        content_width = min(MAX_CONTENT_WIDTH, width - 2 * SIDE_PADDING)
        side = max(SIDE_PADDING, (width - content_width) / 2)
        for section in self.sections:
            section.pack_configure(padx=side)

        room_columns = max(1, min(4, int((content_width + CARD_GAP) // (CARD_WIDTH + CARD_GAP))))
        if room_columns != self._room_columns:
            self._room_columns = room_columns
            self._grid_cards(self._room_cards, room_columns)

        story_columns = max(1, min(3, int((content_width + CARD_GAP) // (STORY_WIDTH + CARD_GAP))))
        if story_columns != self._story_columns:
            self._story_columns = story_columns
            self._grid_cards(self._story_cards, story_columns)

    def go_to_home(self):
        self.scroll_to(self.hero_section)
