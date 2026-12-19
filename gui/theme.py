
from tkinter import font as tkfont
from pathlib import Path

BG = "#252B33"
PANEL = "#2E343D"
FIELD = "#4E535C"
GOLD = "#D4C07F"
GOLD_HOVER = "#BFAA66"
BRONZE = "#5B3D24"
WHITE = "#FFFFFF"
MUTED = "#AEB4BD"
RED = "#B4544C"
RED_HOVER = "#97433C"
CALENDAR_COMPLETED = "#53645A"

RESERVATION_STATUS_COLORS = {
    "active": GOLD,
    "checked_in": "#3B82F6",
    "checked_out": "#22C55E",
    "completed": "#22C55E",
    "cancelled": RED,
}

HEADING = "Georgia"
BODY = "Arial"

# type scale in points. Georgia has old-style digits (3 and 5 hang below the line),
# so prices and codes use the body font even inside headings.
TEXT_SMALL = 11     # uppercase captions, hints, badges
TEXT_BODY = 13      # body text, inputs, buttons
TEXT_LEAD = 15      # navigation links, subtitles, prices
TEXT_TITLE = 19     # card titles
TEXT_SECTION = 30   # section headings
TEXT_HERO = 42      # hero heading

WELCOME_BG = Path(__file__).resolve().parent.parent / "img" / "Rectangle.png"

def heading(size):
    return (HEADING, size, "bold")

def body(size, weight="normal"):
    return (BODY, size, weight)