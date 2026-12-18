from __future__ import annotations

import customtkinter as ctk
from gui import theme
from services import i18n


def create_lang_currency_bar(parent, on_change) -> ctk.CTkFrame:
    """Üst çubukta TR/EN dil ve Şube/USD/TRY/EUR para birimi seçici."""
    bar = ctk.CTkFrame(parent, fg_color="transparent")

    def on_lang(val: str):
        i18n.set_lang(val.lower())
        lang_seg.set(i18n.get_lang().upper())
        if on_change:
            on_change()

    def on_curr(val: str):
        mapping = {
            i18n.t("local_currency"): "BRANCH",
            "USD $": "USD",
            "TRY ₺": "TRY",
            "EUR €": "EUR",
        }
        i18n.set_currency(mapping.get(val, "BRANCH"))
        if on_change:
            on_change()

    lang_seg = ctk.CTkSegmentedButton(
        bar,
        values=["TR", "EN"],
        command=on_lang,
        width=82,
        height=28,
        corner_radius=14,
        fg_color=theme.PANEL,
        selected_color=theme.GOLD,
        selected_hover_color=theme.GOLD_HOVER,
        unselected_color=theme.PANEL,
        unselected_hover_color=theme.FIELD,
        text_color=theme.WHITE,
        font=theme.body(11, "bold"),
    )
    lang_seg.set(i18n.get_lang().upper())
    lang_seg.pack(side="left", padx=(0, 8))

    local_label = i18n.t("local_currency")
    currency_options = [local_label, "USD $", "TRY ₺", "EUR €"]
    cur_rev = {"BRANCH": local_label, "USD": "USD $", "TRY": "TRY ₺", "EUR": "EUR €"}
    curr_menu = ctk.CTkOptionMenu(
        bar,
        values=currency_options,
        command=on_curr,
        width=92,
        height=28,
        corner_radius=14,
        fg_color=theme.PANEL,
        button_color=theme.GOLD,
        button_hover_color=theme.GOLD_HOVER,
        text_color=theme.WHITE,
        dropdown_fg_color=theme.PANEL,
        dropdown_hover_color=theme.FIELD,
        font=theme.body(11, "bold"),
    )
    curr_menu.set(cur_rev.get(i18n.get_currency(), "Local"))
    curr_menu.pack(side="left")
    return bar
