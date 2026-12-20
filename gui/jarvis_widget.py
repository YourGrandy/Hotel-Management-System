from __future__ import annotations

import datetime
import logging
import platform
import threading
import customtkinter as ctk
from gui import theme
from gui.receipt_dialog import show_receipt_dialog
from services.jarvis import JarvisAssistant
from services import i18n

logger = logging.getLogger(__name__)


class JarvisOverlay:
    """Her ekranda sağ alt köşede duran yüzen Jarvis butonu, arka plan sesli komut dinleyici ve sohbet paneli."""

    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.hotel = app.hotel
        self.assistant = JarvisAssistant(self.hotel, app)
        self._language = i18n.get_lang()
        self.is_open = False
        self.is_listening = False
        self._greeted = False
        self._fab_reset_job = None

        # 1. Arka plan sesli komut düğmesi + yüzen Jarvis chatbot düğmesi
        self.bg_mic_fab = ctk.CTkButton(
            master=root,
            text=i18n.t("jarvis_mic"),
            width=46,
            height=46,
            corner_radius=0,
            fg_color=theme.PANEL,
            hover_color=theme.FIELD,
            text_color=theme.GOLD,
            font=theme.body(12, "bold"),
            border_width=2,
            border_color=theme.GOLD,
            command=self._toggle_bg_listen,
        )
        self.bg_mic_fab.place(relx=1.0, rely=1.0, x=-170, y=-24, anchor="se")

        self.fab = ctk.CTkButton(
            master=root,
            text="JARVIS",
            width=136,
            height=46,
            corner_radius=0,
            fg_color=theme.GOLD,
            hover_color=theme.GOLD_HOVER,
            text_color=theme.BG,
            font=theme.heading(14),
            border_width=2,
            border_color=theme.PANEL,
            command=self.toggle,
        )
        self.fab.place(relx=1.0, rely=1.0, x=-24, y=-24, anchor="se")

        # 2. Açılır Jarvis sohbet paneli (başlangıçta gizli, kendi kendine açılmaz)
        self.panel = ctk.CTkFrame(
            master=root,
            width=400,
            height=540,
            corner_radius=0,
            fg_color=theme.BG,
            border_width=1.5,
            border_color=theme.GOLD,
        )
        self.panel.pack_propagate(False)
        self._build_panel()

        if platform.system() == "Darwin":
            root.bind("<Command-j>", lambda _e: self.toggle())
        root.bind("<Control-j>", lambda _e: self.toggle())

        # Arka plan sesli komut dinleyiciyi başlat (chatbot açılmadan komutları çalıştırır)
        self.root.after(450, self._start_bg_voice)

    def _build_panel(self):
        header = ctk.CTkFrame(self.panel, fg_color=theme.PANEL, corner_radius=0, height=54)
        header.pack(fill="x", padx=10, pady=(10, 6))
        header.pack_propagate(False)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.pack(side="left", padx=12, pady=6)

        ctk.CTkLabel(
            title_box,
            text="JARVIS",
            font=theme.heading(16),
            text_color=theme.GOLD,
        ).pack(anchor="w")

        self.status_label = ctk.CTkLabel(
            title_box,
            text=i18n.t("jarvis_ready_background"),
            font=theme.body(10),
            text_color=theme.GOLD,
        )
        self.status_label.pack(anchor="w")

        ctk.CTkButton(
            header,
            text="×",
            width=30,
            height=30,
            corner_radius=0,
            fg_color="transparent",
            hover_color=theme.FIELD,
            text_color=theme.WHITE,
            font=theme.body(13, "bold"),
            command=self.close,
        ).pack(side="right", padx=(2, 8))

        ctk.CTkButton(
            header,
            text=i18n.t("jarvis_clear"),
            width=56,
            height=30,
            corner_radius=0,
            fg_color="transparent",
            hover_color=theme.FIELD,
            text_color=theme.MUTED,
            font=theme.body(12),
            command=self._clear_chat,
        ).pack(side="right", padx=2)

        self.voice_btn = ctk.CTkButton(
            header,
            text=i18n.t("jarvis_mute" if self.assistant.voice_enabled else "jarvis_unmute"),
            width=60,
            height=30,
            corner_radius=0,
            fg_color=theme.FIELD if self.assistant.voice_enabled else theme.PANEL,
            hover_color=theme.GOLD_HOVER,
            text_color=theme.WHITE,
            font=theme.body(12),
            command=self._toggle_voice,
        )
        self.voice_btn.pack(side="right", padx=2)

        for row_items in (
            (
                (
                    i18n.t("jarvis_prompt_branch_label"),
                    i18n.t("jarvis_prompt_branch"),
                ),
                (
                    i18n.t("jarvis_prompt_suggest_label"),
                    i18n.t("jarvis_prompt_suggest"),
                ),
                (
                    i18n.t("jarvis_prompt_available_label"),
                    i18n.t("jarvis_prompt_available"),
                ),
            ),
            (
                (
                    i18n.t("jarvis_prompt_book_label"),
                    i18n.t("jarvis_prompt_book"),
                ),
                (
                    i18n.t("jarvis_prompt_branches_label"),
                    i18n.t("jarvis_prompt_branches"),
                ),
                (
                    i18n.t("jarvis_prompt_occupancy_label"),
                    i18n.t("jarvis_prompt_occupancy"),
                ),
            ),
        ):
            qrow = ctk.CTkFrame(self.panel, fg_color="transparent")
            qrow.pack(fill="x", padx=10, pady=(0, 4))
            for btn_lbl, prompt in row_items:
                ctk.CTkButton(
                    qrow,
                    text=btn_lbl,
                    width=105,
                    height=26,
                    corner_radius=0,
                    fg_color=theme.PANEL,
                    hover_color=theme.FIELD,
                    border_width=1,
                    border_color=theme.GOLD,
                    text_color=theme.GOLD,
                    font=theme.body(11, "bold"),
                    command=lambda p=prompt: self._submit_text(p),
                ).pack(side="left", padx=3, expand=True, fill="x")

        self.chat_scroll = ctk.CTkScrollableFrame(
            self.panel,
            fg_color=theme.PANEL,
            corner_radius=0,
        )
        self.chat_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        input_bar = ctk.CTkFrame(self.panel, fg_color="transparent")
        input_bar.pack(fill="x", padx=10, pady=(0, 10))

        self.entry = ctk.CTkEntry(
            input_bar,
            placeholder_text=i18n.t("jarvis_entry_hint"),
            height=40,
            corner_radius=0,
            fg_color=theme.FIELD,
            border_color=theme.GOLD,
            border_width=1,
            text_color=theme.WHITE,
            font=theme.body(13),
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.entry.bind("<Return>", lambda _e: self._on_send_click())

        self.mic_btn = ctk.CTkButton(
            input_bar,
            text=i18n.t("jarvis_talk"),
            width=58,
            height=40,
            corner_radius=0,
            fg_color=theme.PANEL,
            hover_color=theme.FIELD,
            border_width=1,
            border_color=theme.GOLD,
            text_color=theme.GOLD,
            font=theme.body(12, "bold"),
        )
        self.mic_btn.pack(side="left", padx=(0, 6))
        for w in (self.mic_btn, getattr(self.mic_btn, "_canvas", None), getattr(self.mic_btn, "_text_label", None)):
            if w is not None:
                w.bind("<ButtonPress-1>", self._on_mic_press, add="+")
                w.bind("<ButtonRelease-1>", self._on_mic_release, add="+")

        ctk.CTkButton(
            input_bar,
            text=i18n.t("jarvis_send"),
            width=72,
            height=40,
            corner_radius=0,
            fg_color=theme.GOLD,
            hover_color=theme.GOLD_HOVER,
            text_color=theme.BG,
            font=theme.body(13, "bold"),
            command=self._on_send_click,
        ).pack(side="left")

    # ── Arka Plan Sesli Komut Dinleyici ──────────────────────────────────────
    def _start_bg_voice(self):
        if not self.assistant.bg_listen_enabled or self.is_listening:
            return
        self.assistant.start_bg_listener(
            on_utterance=lambda text: self.root.after(0, lambda t=text: self._on_bg_utterance(t)),
            on_ready=lambda: self.root.after(0, self._on_bg_ready),
            on_hearing=lambda text: self.root.after(0, lambda t=text: self._on_bg_hearing(t)),
            on_status=lambda msg: self.root.after(0, lambda m=msg: self._on_bg_error(m)),
            locale=i18n.speech_locale(),
        )

    def _on_bg_ready(self):
        if not self.assistant.bg_listen_enabled:
            return
        self.bg_mic_fab.configure(text=i18n.t("jarvis_mic"), fg_color=theme.PANEL, border_color=theme.GOLD, text_color=theme.GOLD)
        self._set_status(i18n.t("jarvis_ready_background"), theme.GOLD)

    def _on_bg_hearing(self, _text: str):
        if not self.assistant.bg_listen_enabled or self.is_listening:
            return
        self.bg_mic_fab.configure(border_color="#4ADE80", text_color="#4ADE80")
        self.root.after(
            700,
            lambda: self.bg_mic_fab.configure(border_color=theme.GOLD, text_color=theme.GOLD)
            if self.assistant.bg_listen_enabled
            else None,
        )

    def _on_bg_error(self, msg: str):
        self.bg_mic_fab.configure(text=i18n.t("jarvis_mic") + "!", fg_color=theme.BG, border_color=theme.RED, text_color=theme.RED)
        self._set_status(msg, theme.RED)
        self._flash_fab(i18n.t("jarvis_mic_permission"), 4000)

    def _toggle_bg_listen(self):
        self.assistant.bg_listen_enabled = not self.assistant.bg_listen_enabled
        if self.assistant.bg_listen_enabled:
            self.bg_mic_fab.configure(text=i18n.t("jarvis_mic"), fg_color=theme.PANEL, border_color=theme.GOLD, text_color=theme.GOLD)
            self._start_bg_voice()
            self._set_status(i18n.t("jarvis_starting"), theme.GOLD)
            self._flash_fab(i18n.t("jarvis_listening_fab"))
        else:
            self.assistant.stop_bg_listener()
            self.bg_mic_fab.configure(text=i18n.t("jarvis_mic"), fg_color=theme.BG, border_color=theme.FIELD, text_color=theme.MUTED)
            self._set_status(i18n.t("jarvis_background_off"), theme.MUTED)
            self._flash_fab(i18n.t("jarvis_off_fab"))

    def _flash_fab(self, label_text: str, duration_ms: int = 2400):
        if self._fab_reset_job is not None:
            try:
                self.root.after_cancel(self._fab_reset_job)
            except Exception:
                pass
        self.fab.configure(text=label_text)
        self._fab_reset_job = self.root.after(
            duration_ms,
            lambda: self.fab.configure(text="JARVIS"),
        )

    def _on_bg_utterance(self, text: str):
        if self.is_listening or self.assistant.is_speaking:
            return
        spoken, action = self.assistant.respond_background(text)
        if not action:
            return

        booking = action.get("start_booking")
        if booking:
            self._flash_fab(f"Oda #{booking['room_id']}")
        elif action.get("set_branch"):
            self._flash_fab(i18n.t("jarvis_branch_changed"))
        elif action.get("navigate"):
            self._flash_fab(i18n.t("jarvis_opening"))
        elif action.get("show_receipt"):
            self._flash_fab("PDF / QR")
        elif action.get("refresh"):
            self._flash_fab(i18n.t("jarvis_updated"))

        self.root.after(80, lambda a=action: self._execute_action(a))

        if self.assistant.voice_enabled and spoken:
            threading.Thread(
                target=self.assistant.speak,
                args=(spoken,),
                daemon=True,
            ).start()

    # ── Görünürlük & Katman Yönetimi ─────────────────────────────────────────
    def raise_overlay(self):
        if self.app.current_page_name != "customer":
            self.hide_overlay()
            return
        self.bg_mic_fab.place(relx=1.0, rely=1.0, x=-170, y=-24, anchor="se")
        self.fab.place(relx=1.0, rely=1.0, x=-24, y=-24, anchor="se")
        self.bg_mic_fab.lift()
        self.fab.lift()
        if self.is_open:
            self.panel.lift()

    def hide_overlay(self):
        self.bg_mic_fab.place_forget()
        self.fab.place_forget()
        if self.is_open:
            self.close()
        else:
            self.panel.place_forget()

    def toggle(self):
        if self.is_open:
            self.close()
        else:
            self.open()

    def open(self):
        if self.app.current_page_name != "customer":
            return
        self.is_open = True
        self.assistant.play_chime()
        self.panel.place(relx=1.0, rely=1.0, x=-24, y=-80, anchor="se")
        self.panel.lift()
        self.bg_mic_fab.lift()
        self.fab.lift()
        if not self._greeted:
            self._greeted = True
            self._add_bubble(i18n.t("jarvis_welcome"), sender="jarvis")
        self.entry.focus_set()

    def close(self):
        self.is_open = False
        self.assistant.stop_speaking()
        self.assistant.stop_listening()
        self.panel.place_forget()

    def _clear_chat(self):
        for child in self.chat_scroll.winfo_children():
            child.destroy()
        self._greeted = False
        self.open()

    def _toggle_voice(self):
        self.assistant.voice_enabled = not self.assistant.voice_enabled
        if self.assistant.voice_enabled:
            self.voice_btn.configure(text=i18n.t("jarvis_mute"), fg_color=theme.FIELD)
            self._set_status(i18n.t("jarvis_voice_on"), theme.GOLD)
        else:
            self.assistant.stop_speaking()
            self.voice_btn.configure(text=i18n.t("jarvis_unmute"), fg_color=theme.PANEL)
            self._set_status(i18n.t("jarvis_voice_off"), theme.MUTED)

    def refresh_language(self):
        language = i18n.get_lang()
        if language == self._language:
            return
        self._language = language
        self.bg_mic_fab.configure(text=i18n.t("jarvis_mic"))
        was_open = self.is_open
        self.assistant.stop_speaking()
        self.assistant.stop_listening()
        self.assistant.stop_bg_listener()
        self.is_listening = False
        self._greeted = False

        for child in self.panel.winfo_children():
            child.destroy()
        self._build_panel()

        if self.assistant.bg_listen_enabled:
            self._start_bg_voice()
        else:
            self._set_status(i18n.t("jarvis_background_off"), theme.MUTED)

        if was_open:
            self.panel.place(relx=1.0, rely=1.0, x=-24, y=-80, anchor="se")
            self.panel.lift()
            self._add_bubble(i18n.t("jarvis_welcome"), sender="jarvis")
            self._greeted = True

    def _set_status(self, text: str, color: str = theme.MUTED):
        self.status_label.configure(text=text, text_color=color)

    # ── Sohbet Balonları ─────────────────────────────────────────────────────
    def _add_bubble(self, text: str, sender: str = "jarvis"):
        row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        row.pack(fill="x", pady=4, padx=4)

        is_user = sender == "user"
        bubble = ctk.CTkFrame(
            row,
            fg_color=theme.FIELD if is_user else theme.BG,
            corner_radius=0,
            border_width=1,
            border_color=theme.GOLD if is_user else "#3C434F",
        )
        bubble.pack(side="right" if is_user else "left", anchor="e" if is_user else "w", padx=2)

        ctk.CTkLabel(
            bubble,
            text=text,
            font=theme.body(12),
            text_color=theme.WHITE,
            justify="left",
            wraplength=295,
        ).pack(padx=10, pady=7)

        self.root.after(40, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        try:
            self.chat_scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    # ── Mesaj Gönderme & Basılı Tut-Konuş ────────────────────────────────────
    def _on_send_click(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self._submit_text(text)

    def _submit_text(self, text: str):
        self.assistant.stop_speaking()
        self._add_bubble(text, sender="user")
        self._set_status(i18n.t("jarvis_thinking"), theme.GOLD)

        def worker():
            try:
                reply, action = self.assistant.respond(text)
                speech_text = self.assistant.last_speech or reply
            except Exception:
                logger.exception("Jarvis failed to process a chat message.")
                reply = i18n.t("jarvis_error")
                action = None
                speech_text = reply

            self.root.after(
                0,
                lambda: self._on_response_ready(reply, action, speech_text),
            )

        threading.Thread(target=worker, daemon=True).start()

    def _on_response_ready(self, reply: str, action: dict | None, speech_text: str):
        self._add_bubble(reply, sender="jarvis")
        self._scroll_to_bottom()
        if action:
            self.root.after(40, lambda a=action: self._execute_action(a))

        if self.assistant.voice_enabled:
            self._set_status(i18n.t("jarvis_speaking"), theme.GOLD)
            threading.Thread(
                target=self.assistant.speak,
                args=(
                    speech_text,
                    lambda: self.root.after(
                        0,
                        lambda: self._set_status(i18n.t("jarvis_ready"), theme.MUTED),
                    ),
                ),
                daemon=True,
            ).start()
        else:
            self._set_status(i18n.t("jarvis_ready"), theme.MUTED)

    def _on_mic_press(self, _event=None):
        if self.is_listening:
            return
        self.assistant.stop_bg_listener()
        ok, err = self.assistant.start_push_to_talk(locale=i18n.speech_locale())
        if not ok:
            self._start_bg_voice()
            self._add_bubble(err, sender="jarvis")
            return
        self.is_listening = True
        self.mic_btn.configure(fg_color=theme.RED, text_color=theme.WHITE)
        self._set_status(i18n.t("jarvis_listening_release"), theme.GOLD)

    def _on_mic_release(self, _event=None):
        if not self.is_listening:
            return
        self.is_listening = False
        self.mic_btn.configure(fg_color=theme.FIELD, text_color=theme.GOLD)
        self._set_status(i18n.t("jarvis_processing"), theme.GOLD)

        def worker():
            ok, result = self.assistant.finish_push_to_talk()
            self.root.after(0, lambda: self._on_listen_done(ok, result))

        threading.Thread(target=worker, daemon=True).start()

    def _on_listen_done(self, ok: bool, result: str):
        self.mic_btn.configure(fg_color=theme.PANEL, text_color=theme.GOLD)
        self._start_bg_voice()
        self._set_status(i18n.t("jarvis_ready"), theme.MUTED)
        if ok and result:
            self._submit_text(result)
        elif result:
            self._add_bubble(result, sender="jarvis")

    def _execute_action(self, action: dict):
        if action.get("admin_login"):
            # Jarvis checked the password; the login state belongs to the window
            self.app.is_admin = True

        if action.get("refresh"):
            self.app.refresh_current_page()
            return

        map_act = action.get("map_action")
        if map_act:
            if self.app.current_page_name != "customer":
                self.app.show("customer")
            page = self.app.page
            bid = map_act.get("branch_id")
            if bid and hasattr(page, "set_branch"):
                page.set_branch(bid, focus_map=(map_act.get("type") in ("zoom", "open_gmaps", "directions")))
            mtype = map_act.get("type")
            if mtype == "zoom" and hasattr(page, "zoom_map"):
                page.zoom_map(int(map_act.get("delta", 2)))
                if hasattr(page, "scroll_to") and hasattr(page, "map_section"):
                    page.scroll_to(page.map_section)
            elif mtype == "layer" and hasattr(page, "set_map_layer"):
                page.set_map_layer(map_act.get("layer", "hybrid"))
                if hasattr(page, "scroll_to") and hasattr(page, "map_section"):
                    page.scroll_to(page.map_section)
            elif mtype == "world" and hasattr(page, "reset_world_map"):
                page.reset_world_map()
                if hasattr(page, "scroll_to") and hasattr(page, "map_section"):
                    page.scroll_to(page.map_section)
            elif mtype == "open_gmaps" and hasattr(page, "open_google_maps"):
                page.open_google_maps(directions=False)
            elif mtype == "directions" and hasattr(page, "open_google_maps"):
                page.open_google_maps(directions=True)
            return

        if action.get("set_branch") and not action.get("start_booking"):
            if self.app.current_page_name != "customer":
                self.app.show("customer")
            if hasattr(self.app.page, "set_branch"):
                self.app.page.set_branch(action["set_branch"])
            return

        if action.get("navigate"):
            self.app.show(action["navigate"])
            return

        if action.get("show_receipt"):
            res = self.hotel.get_reservation(action["show_receipt"])
            if res:
                branch = self.hotel.get_branch(res.branch_id)
                show_receipt_dialog(self.root, res, branch=branch)
            return

        booking = action.get("start_booking")
        if booking:
            if self.app.current_page_name != "customer":
                self.app.show("customer")
            page = self.app.page
            try:
                if booking.get("branch_id") and hasattr(page, "set_branch"):
                    page.set_branch(booking["branch_id"])
                checkin = datetime.date.fromisoformat(booking["checkin"])
                checkout = datetime.date.fromisoformat(booking["checkout"])
                guests = int(booking.get("guests", 1))
                room = self.hotel.get_room(booking["room_id"])
                if hasattr(page, "checkin_entry"):
                    page.checkin_entry.set_date(checkin)
                    page.checkout_entry.configure(mindate=checkin + datetime.timedelta(days=1))
                    page.checkout_entry.set_date(checkout)
                if hasattr(page, "guests_menu"):
                    page.guests_menu.set(str(guests))
                if hasattr(page, "check_availability"):
                    page.check_availability()
                if room is not None and hasattr(page, "_open_booking_dialog"):
                    self.root.after(140, lambda: page._open_booking_dialog(room, checkin, checkout))
            except Exception:
                pass
