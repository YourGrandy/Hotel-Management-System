from . import theme
import customtkinter as ctk

def label(parent, text, size=14, color=theme.WHITE, serif=False):
    font = theme.heading(size) if serif else theme.body(size)
    return ctk.CTkLabel(parent, text=text, text_color=color, font=font)

def entry(parent, text, width=140, height=28):
    return ctk.CTkEntry(parent, placeholder_text=text, fg_color=theme.FIELD, border_color=theme.MUTED, width=width, height=height,
                        border_width=1, text_color=theme.WHITE,
                        placeholder_text_color=theme.MUTED, font=theme.body(14))
def button(parent, text, command, width=140, kind="gold", **optional):
    colors = {
        "gold": (theme.GOLD, theme.GOLD_HOVER, theme.BG),
        "ghost": ("transparent", theme.FIELD, theme.WHITE),
        "danger": (theme.RED, theme.RED_HOVER, theme.WHITE),
    }[kind]
    return ctk.CTkButton(parent, command=command, width=width, fg_color=colors[0], hover_color=colors[1],
                         text_color=colors[2], font=theme.body(14, "bold"), text=text, **optional)
def text(canvas, x, y, content, size=14, color=theme.WHITE, serif=False, anchor="center"):
    font = theme.heading(size) if serif else theme.body(size)
    return canvas.create_text(x, y, text=content, fill=color, font=font, anchor=anchor)

# def __init__(self,
#                  master: Any,
#                  width: int = 140,
#                  height: int = 28,
#                  corner_radius: Optional[int] = None,
#                  border_width: Optional[int] = None,

#                  bg_color: Union[str, Tuple[str, str]] = "transparent",
#                  fg_color: Optional[Union[str, Tuple[str, str]]] = None,
#                  border_color: Optional[Union[str, Tuple[str, str]]] = None,
#                  text_color: Optional[Union[str, Tuple[str, str]]] = None,
#                  placeholder_text_color: Optional[Union[str, Tuple[str, str]]] = None,

#                  textvariable: Union[tkinter.Variable, None] = None,
#                  placeholder_text: Union[str, None] = None,
#                  font: Optional[Union[tuple, CTkFont]] = None,
#                  state: str = tkinter.NORMAL,
#                  **kwargs):