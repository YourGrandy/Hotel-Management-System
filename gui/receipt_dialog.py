from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk

from gui import theme
from services import i18n
from services.receipt import generate_receipt_pdf, make_qr_image, qr_payload_for_reservation


def show_receipt_dialog(parent, reservation, branch=None):
    """Rezervasyon onayı sonrası PDF fiş ve resepsiyon QR kod penceresini açar."""
    dialog = ctk.CTkToplevel(parent)
    dialog.title(
        i18n.tf(
            "receipt_dialog_title",
            reservation_id=reservation.reservation_id,
        )
    )
    dialog.configure(fg_color=theme.BG)
    dialog.resizable(False, False)

    root = parent.winfo_toplevel()
    dialog.transient(root)
    root.update_idletasks()
    w, h = 500, 620
    x = root.winfo_rootx() + max(0, (root.winfo_width() - w) // 2)
    y = root.winfo_rooty() + max(0, (root.winfo_height() - h) // 2)
    dialog.geometry(f"{w}x{h}+{x}+{y}")
    dialog.grab_set()

    header = ctk.CTkFrame(dialog, fg_color=theme.PANEL, corner_radius=14, border_width=1, border_color=theme.GOLD)
    header.pack(fill="x", padx=22, pady=(18, 12))

    city_txt = f"LoftHouse {branch.city}" if branch else i18n.t("boutique_hotel", "LoftHouse Boutique Hotel")
    ctk.CTkLabel(
        header,
        text=f"✦  {city_txt}",
        font=theme.heading(18),
        text_color=theme.GOLD,
    ).pack(pady=(12, 2))
    ctk.CTkLabel(
        header,
        text=f"{reservation.reservation_id}  ·  {i18n.status_label(reservation.status)}",
        font=theme.body(13, "bold"),
        text_color=theme.WHITE,
    ).pack(pady=(0, 12))

    # Scannable QR image
    payload = qr_payload_for_reservation(reservation, branch)
    qr_pil = make_qr_image(payload, box_size=6, border=3)
    qr_img = ctk.CTkImage(light_image=qr_pil, dark_image=qr_pil, size=(195, 195))

    qr_box = ctk.CTkFrame(dialog, fg_color="#FFFFFF", corner_radius=14)
    qr_box.pack(pady=8)
    qr_lbl = ctk.CTkLabel(qr_box, text="", image=qr_img)
    qr_lbl.pack(padx=10, pady=10)
    qr_lbl._qr_ref = qr_img

    ctk.CTkLabel(
        dialog,
        text=i18n.t("reception_qr"),
        font=theme.body(11),
        text_color=theme.MUTED,
    ).pack(pady=(0, 10))

    details = ctk.CTkFrame(dialog, fg_color=theme.PANEL, corner_radius=12)
    details.pack(fill="x", padx=22, pady=(0, 14))

    rows = [
        (i18n.t("guest_label"), reservation.guest.full_name),
        (i18n.t("room_label"), f"#{reservation.room_id} ({i18n.translate(reservation.room_name)})"),
        (
            i18n.t("dates_label", "Dates"),
            f"{reservation.check_in}  →  {reservation.check_out} "
            f"({i18n.tf('nights_count', count=reservation.nights)})",
        ),
        (i18n.t("total_label"), i18n.format_price(reservation.total_price, branch)),
    ]
    for k, v in rows:
        r = ctk.CTkFrame(details, fg_color="transparent")
        r.pack(fill="x", padx=14, pady=5)
        ctk.CTkLabel(r, text=k, font=theme.body(12, "bold"), text_color=theme.MUTED).pack(side="left")
        ctk.CTkLabel(r, text=v, font=theme.body(12, "bold"), text_color=theme.WHITE).pack(side="right")

    def save_pdf():
        default_name = f"LoftHouse_{reservation.reservation_id}.pdf"
        path = filedialog.asksaveasfilename(
            parent=dialog,
            title=i18n.t("save_receipt_title"),
            defaultextension=".pdf",
            initialfile=default_name,
            filetypes=[("PDF files", "*.pdf")],
        )
        if not path:
            return
        try:
            saved = generate_receipt_pdf(reservation, Path(path), branch=branch)
            messagebox.showinfo(
                i18n.t("receipt_saved"),
                i18n.tf("receipt_saved_message", path=saved),
                parent=dialog,
            )
        except Exception as exc:
            messagebox.showerror(i18n.t("receipt_error"), i18n.translate(str(exc)), parent=dialog)

    btn_row = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_row.pack(fill="x", padx=22, pady=(4, 18))

    ctk.CTkButton(
        btn_row,
        text=i18n.t("close"),
        width=110,
        height=40,
        corner_radius=20,
        fg_color="transparent",
        hover_color=theme.FIELD,
        border_width=1,
        border_color=theme.FIELD,
        text_color=theme.WHITE,
        font=theme.body(13),
        command=dialog.destroy,
    ).pack(side="left")

    ctk.CTkButton(
        btn_row,
        text=i18n.t("save_pdf_receipt"),
        width=220,
        height=40,
        corner_radius=20,
        fg_color=theme.GOLD,
        hover_color=theme.GOLD_HOVER,
        text_color=theme.BG,
        font=theme.body(13, "bold"),
        command=save_pdf,
    ).pack(side="right")
