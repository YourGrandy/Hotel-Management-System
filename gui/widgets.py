from . import theme
import customtkinter as ctk
from tkinter import ttk
from services import i18n

def scale_of(widget):
    """Screen scaling (for example 2.0 on a high resolution laptop)."""
    return ctk.ScalingTracker.get_widget_scaling(widget)

def label(parent, text, size=14, color=theme.WHITE, serif=False, weight="normal", **options):
    font = theme.heading(size) if serif else theme.body(size, weight)
    return ctk.CTkLabel(parent, text=i18n.translate(text), text_color=color, font=font, **options)

def entry(parent, text, width=140, height=28, **options):
    return ctk.CTkEntry(parent, placeholder_text=i18n.translate(text), fg_color=theme.FIELD, border_color=theme.MUTED, width=width, height=height,
                        border_width=1, text_color=theme.WHITE,
                        placeholder_text_color=theme.MUTED, font=theme.body(14), **options)
def button(parent, text, command, width=140, kind="gold", size=14, weight="bold", **options):
    colors = {
        "gold": (theme.GOLD, theme.GOLD_HOVER, theme.BG),
        "ghost": ("transparent", theme.FIELD, theme.WHITE),
        "danger": (theme.RED, theme.RED_HOVER, theme.WHITE),
    }[kind]
    return ctk.CTkButton(parent, command=command, width=width, fg_color=colors[0], hover_color=colors[1],
                         text_color=colors[2], font=theme.body(size, weight), text=i18n.translate(text), **options)
def text(canvas, x, y, content, size=14, color=theme.WHITE, serif=False, anchor="center", weight='normal', **options):
    font = theme.heading(size) if serif else theme.body(size, weight)
    return canvas.create_text(x, y, text=i18n.translate(content), fill=color, font=font, anchor=anchor, **options)

def combo(parent, values, width=200):
    display_values = [i18n.translate(value) for value in values]
    box = ctk.CTkComboBox(parent, values=display_values, width=width, height=42, corner_radius=0,
                          state="readonly", fg_color=theme.FIELD, border_color=theme.MUTED,
                          button_color=theme.GOLD, button_hover_color=theme.GOLD_HOVER,
                          text_color=theme.WHITE, font=theme.body(14))
    box.set(display_values[0])
    return box

def set_text(field, value):
    field.delete(0, "end")
    field.insert(0, str(value))

class Form(ctk.CTkFrame):
    """A grid of captioned inputs. fields = [(key, caption, placeholder or list of choices)]"""

    def __init__(self, parent, fields, columns=3, width=200):
        super().__init__(parent, fg_color="transparent")
        self.inputs = {}
        for index, (key, caption, hint) in enumerate(fields):
            cell = ctk.CTkFrame(self, fg_color="transparent")
            cell.grid(row=index // columns, column=index % columns, padx=(0, 16), pady=6, sticky="w")
            label(cell, caption, 12, theme.MUTED).pack(anchor="w")
            if isinstance(hint, list):
                self.inputs[key] = combo(cell, hint, width)
            else:
                self.inputs[key] = entry(cell, hint, width)
            self.inputs[key].pack()

    def values(self):
        return {
            key: i18n.source_text(widget.get()) if isinstance(widget, ctk.CTkComboBox) else widget.get()
            for key, widget in self.inputs.items()
        }
    
    # Here widget is entry or combo widgets from widgets.py
    # CTkEntry.get() returns the text currently in the entry as a Python string. If it's empty returns ""
    # CTkComboBox.get() returns the text currently shown in the combo box as a python string

    def set(self, key, value):
        widget = self.inputs[key]
        if isinstance(widget, ctk.CTkComboBox):
            widget.set(i18n.translate(str(value)))
            # CTkComboBox.set("val") changes the text displayed in the combo box to "val". The string can be outside the dropdown’s values list.
        else:
            set_text(widget, value)
            # Not a customtkinter method. You can find this method on the line 37 widgets.py

class Table(ctk.CTkFrame):
    """A dark ttk.Treeview with a scrollbar. columns = [(title, width)]"""

    def __init__(self, parent, columns, height=10):
        super().__init__(parent, fg_color=theme.PANEL, corner_radius=0)
        scale = scale_of(self)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Hotel.Treeview", background=theme.PANEL, fieldbackground=theme.PANEL,
                        foreground=theme.WHITE, borderwidth=0, rowheight=int(30 * scale),
                        font=(theme.BODY, -int(13 * scale)))
        style.configure("Hotel.Treeview.Heading", background=theme.BG, foreground=theme.GOLD,
                        relief="flat", font=(theme.BODY, -int(13 * scale), "bold"))
        style.map("Hotel.Treeview", background=[("selected", theme.GOLD)],
                  foreground=[("selected", theme.BG)])
        style.map("Hotel.Treeview.Heading", background=[("active", theme.FIELD)])

        names = [i18n.translate(title) for title, _ in columns]
        self.tree = ttk.Treeview(self, columns=names, show="headings", height=height,
                                 style="Hotel.Treeview", selectmode="browse")
        for title, width in columns:
            localized_title = i18n.translate(title)
            self.tree.heading(localized_title, text=localized_title)
            self.tree.column(localized_title, width=int(width * scale), anchor="center")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

    def fill(self, rows):
        """rows = [(unique id, [cell values])]"""
        # the admin panel refills tables automatically, so keep the chosen row and the scroll position
        chosen = self.selected()
        scroll_top = self.tree.yview()[0]
        self.tree.delete(*self.tree.get_children())
        for key, values in rows:
            self.tree.insert("", "end", iid=str(key), values=values)
        if chosen and self.tree.exists(chosen):
            self.tree.selection_set(chosen)
        self.tree.yview_moveto(scroll_top)

    def selected(self):
        chosen = self.tree.selection()
        return chosen[0] if chosen else None

    def on_select(self, function):
        last_selected = [None]  # a list, so the inner function can change it

        def changed(_event):
            # fill() selects the same row again; that must not overwrite a form the admin is editing
            if self.selected() != last_selected[0]:
                last_selected[0] = self.selected()
                function()

        self.tree.bind("<<TreeviewSelect>>", changed)