import datetime
import re

import customtkinter as ctk

from services import i18n
from . import theme
from .widgets import button, label


CARD_METHOD = "Credit/Debit Card"
HOTEL_METHOD = "Pay at Hotel"


def expiry_dropdown_options(today=None):
    today = today or datetime.date.today()
    months = [f"{month:02d}" for month in range(1, 13)]
    years = [f"{year % 100:02d}" for year in range(today.year, today.year + 11)]
    return months, years


def validate_card_details(cardholder, card_number, expiry, cvv, today=None):
    if not cardholder.strip():
        return i18n.t("card_name_required")

    normalized_number = card_number.replace(" ", "")
    if not re.fullmatch(r"[0-9]{16}", normalized_number):
        return i18n.t("card_number_invalid")

    match = re.fullmatch(r"([0-9]{2})/([0-9]{2})", expiry.strip())
    if not match:
        return i18n.t("card_expiry_invalid")

    month = int(match.group(1))
    year = 2000 + int(match.group(2))
    today = today or datetime.date.today()
    if month < 1 or month > 12:
        return i18n.t("card_expiry_invalid")
    if (year, month) < (today.year, today.month):
        return i18n.t("card_expired")

    if not re.fullmatch(r"[0-9]{3,4}", cvv.strip()):
        return i18n.t("card_cvv_invalid")
    return None


class PaymentDialog(ctk.CTkToplevel):
    def __init__(
        self,
        parent,
        *,
        hotel_name,
        room_name,
        room_id,
        checkin,
        checkout,
        guests_count,
        total,
        on_confirm,
        on_back,
    ):
        super().__init__(parent)
        self._on_confirm = on_confirm
        self._on_back = on_back

        self.title(i18n.t("payment_title"))
        self.configure(fg_color=theme.BG)
        self.resizable(False, False)
        root = parent.winfo_toplevel()
        self.transient(root)
        width, height = 560, 720
        root.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - width) // 2
        y = root.winfo_rooty() + (root.winfo_height() - height) // 2
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        self.protocol("WM_DELETE_WINDOW", self._go_back)

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=26, pady=20)

        label(
            content,
            text=i18n.t("payment_title"),
            size=theme.TEXT_SECTION - 6,
            color=theme.GOLD,
            serif=True,
        ).pack(anchor="w", pady=(0, 12))

        summary = ctk.CTkFrame(
            content,
            fg_color=theme.PANEL,
            corner_radius=16,
            border_width=1,
            border_color=theme.GOLD,
        )
        summary.pack(fill="x", pady=(0, 14))
        label(
            summary,
            text=i18n.t("booking_summary"),
            size=theme.TEXT_TITLE - 2,
            color=theme.GOLD,
            serif=True,
        ).pack(anchor="w", padx=16, pady=(12, 4))

        self._summary_row(summary, "payment_hotel", hotel_name)
        self._summary_row(summary, "payment_room", f"{room_name} · #{room_id}")
        self._summary_row(summary, "payment_dates", f"{checkin}  →  {checkout}")
        self._summary_row(summary, "payment_guests", str(guests_count))
        self._summary_row(summary, "payment_total", total, final=True)

        label(
            content,
            text=i18n.t("payment_method_title"),
            size=theme.TEXT_BODY,
            color=theme.GOLD,
            weight="bold",
        ).pack(anchor="w", pady=(2, 6))

        self.payment_method = ctk.StringVar(self, value="card")
        methods = ctk.CTkFrame(content, fg_color="transparent")
        methods.pack(fill="x", pady=(0, 8))
        for text, value in (
            (i18n.t("payment_card"), "card"),
            (i18n.t("payment_pay_at_hotel"), "hotel"),
        ):
            ctk.CTkRadioButton(
                methods,
                text=text,
                value=value,
                variable=self.payment_method,
                command=self._update_card_fields,
                fg_color=theme.GOLD,
                hover_color=theme.GOLD_HOVER,
                text_color=theme.WHITE,
                font=theme.body(theme.TEXT_BODY),
            ).pack(anchor="w", pady=4)

        self.card_fields = ctk.CTkFrame(
            content,
            fg_color=theme.PANEL,
            corner_radius=14,
        )
        self.card_fields.pack(fill="x", pady=(0, 8))

        self.cardholder_entry = self._card_entry("cardholder_name")
        self.card_number_entry = self._card_entry("card_number")

        card_row = ctk.CTkFrame(self.card_fields, fg_color="transparent")
        card_row.pack(fill="x", padx=12, pady=(0, 8))
        today = datetime.date.today()
        months, years = expiry_dropdown_options(today)
        expiry_frame = ctk.CTkFrame(card_row, fg_color="transparent")
        expiry_frame.pack(side="left", fill="x", expand=True, padx=(0, 6))
        label(
            expiry_frame,
            text=i18n.t("card_expiry"),
            size=theme.TEXT_SMALL,
            color=theme.MUTED,
        ).pack(anchor="w", pady=(0, 2))
        expiry_menus = ctk.CTkFrame(expiry_frame, fg_color="transparent")
        expiry_menus.pack(fill="x")
        menu_options = {
            "height": 36,
            "corner_radius": 8,
            "fg_color": theme.FIELD,
            "button_color": theme.GOLD,
            "button_hover_color": theme.GOLD_HOVER,
            "text_color": theme.WHITE,
            "dropdown_fg_color": theme.PANEL,
            "dropdown_hover_color": theme.FIELD,
            "dropdown_text_color": theme.WHITE,
            "font": theme.body(theme.TEXT_BODY),
        }
        self.expiry_month_menu = ctk.CTkOptionMenu(
            expiry_menus,
            values=months,
            width=85,
            **menu_options,
        )
        self.expiry_month_menu.set(f"{today.month:02d}")
        self.expiry_month_menu.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.expiry_year_menu = ctk.CTkOptionMenu(
            expiry_menus,
            values=years,
            width=95,
            **menu_options,
        )
        self.expiry_year_menu.set(f"{today.year % 100:02d}")
        self.expiry_year_menu.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.cvv_entry = self._card_entry("card_cvv", parent=card_row, width=120)
        self.cvv_entry.pack(side="right", fill="x", expand=True, padx=(6, 0))

        label(
            content,
            text=i18n.t("demo_payment_notice"),
            size=theme.TEXT_SMALL,
            color=theme.MUTED,
            wraplength=500,
            justify="left",
        ).pack(anchor="w", pady=(0, 4))
        self.error_label = ctk.CTkLabel(
            content,
            text="",
            text_color=theme.RED,
            font=theme.body(theme.TEXT_SMALL),
            wraplength=500,
            anchor="w",
        )
        self.error_label.pack(fill="x", pady=(0, 4))

        actions = ctk.CTkFrame(content, fg_color="transparent")
        actions.pack(fill="x", side="bottom", pady=(8, 0))
        button(
            actions,
            text=i18n.t("back"),
            command=self._go_back,
            width=130,
            height=42,
            corner_radius=21,
            kind="ghost",
            border_width=1,
            border_color=theme.FIELD,
        ).pack(side="left")
        button(
            actions,
            text=i18n.t("pay_confirm"),
            command=self._confirm,
            width=200,
            height=42,
            corner_radius=21,
            kind="gold",
        ).pack(side="right")

        self.grab_set()

    def _summary_row(self, parent, key, value, final=False):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(2, 4 if not final else 12))
        color = theme.GOLD if final else theme.MUTED
        weight = "bold" if final else "normal"
        label(row, text=i18n.t(key), size=theme.TEXT_BODY, color=color, weight=weight).pack(side="left")
        label(
            row,
            text=value,
            size=theme.TEXT_BODY,
            color=theme.GOLD if final else theme.WHITE,
            weight="bold" if final else "normal",
        ).pack(side="right")

    def _card_entry(self, key, parent=None, width=430):
        parent = parent or self.card_fields
        field = ctk.CTkEntry(
            parent,
            placeholder_text=i18n.t(key),
            width=width,
            height=36,
            fg_color=theme.FIELD,
            border_color=theme.MUTED,
            border_width=1,
            text_color=theme.WHITE,
            placeholder_text_color=theme.MUTED,
            font=theme.body(theme.TEXT_BODY),
        )
        if parent is self.card_fields:
            field.pack(fill="x", padx=12, pady=(8, 0))
        return field

    def _update_card_fields(self):
        if self.payment_method.get() == "card":
            self.card_fields.pack(fill="x", pady=(0, 8))
        else:
            self.card_fields.pack_forget()

    def _go_back(self):
        self._clear_card_fields()
        self.grab_release()
        self.destroy()
        self._on_back()

    def _clear_card_fields(self):
        for field in (
            self.cardholder_entry,
            self.card_number_entry,
            self.cvv_entry,
        ):
            field.delete(0, "end")

    def _confirm(self):
        if self.payment_method.get() == "card":
            error = validate_card_details(
                self.cardholder_entry.get(),
                self.card_number_entry.get(),
                f"{self.expiry_month_menu.get()}/{self.expiry_year_menu.get()}",
                self.cvv_entry.get(),
            )
            if error:
                self.error_label.configure(text=error)
                return
            payment_method = CARD_METHOD
            payment_status = "Paid"
        else:
            payment_method = HOTEL_METHOD
            payment_status = HOTEL_METHOD

        if self._on_confirm(payment_method, payment_status):
            self._clear_card_fields()
            self.grab_release()
            self.destroy()
