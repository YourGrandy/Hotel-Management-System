from . import theme
import customtkinter as ctk

def label(parent, text, size=14, color=theme.WHITE, serif=False, **options):
    font = theme.heading(size) if serif else theme.body(size)
    return ctk.CTkLabel(parent, text=text, text_color=color, font=font, **options)

def entry(parent, text, width=140, height=28, **options):
    return ctk.CTkEntry(parent, placeholder_text=text, fg_color=theme.FIELD, border_color=theme.MUTED, width=width, height=height,
                        border_width=1, text_color=theme.WHITE,
                        placeholder_text_color=theme.MUTED, font=theme.body(14), **options)
def button(parent, text, command, width=140, kind="gold", size=14, weight="bold", **options):
    colors = {
        "gold": (theme.GOLD, theme.GOLD_HOVER, theme.BG),
        "ghost": ("transparent", theme.FIELD, theme.WHITE),
        "danger": (theme.RED, theme.RED_HOVER, theme.WHITE),
    }[kind]
    return ctk.CTkButton(parent, command=command, width=width, fg_color=colors[0], hover_color=colors[1],
                         text_color=colors[2], font=theme.body(size, weight), text=text, **options)
def text(canvas, x, y, content, size=14, color=theme.WHITE, serif=False, anchor="center", weight='normal', **options):
    font = theme.heading(size) if serif else theme.body(size, weight)
    return canvas.create_text(x, y, text=content, fill=color, font=font, anchor=anchor, **options)

# def text(self, x, y, value, size, anchor="center", justify="center", serif=False, color=theme.WHITE, **options): # For adding text to canvas
    # font = theme.heading(size=size) if serif else theme.body(size=size)
    # self.create_text(x, y, text=value, font=font, anchor=anchor, justify=justify, fill=color, **options)
    # Justify - specifies how to justify the text within its bounding region. The value must be one of left, right, or center. This option will only matter if the text is displayed as multiple lines. The default value is left.