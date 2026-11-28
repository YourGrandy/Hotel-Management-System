
from tkinter import font as tkfont

BG = "#252B33"
PANEL = "#2E343D"
FIELD = "#4E535C"
GOLD = "#D4C07F"
GOLD_HOVER = "#BFAA66"
WHITE = "#FFFFFF"
MUTED = "#AEB4BD"
RED = "#B4544C"
RED_HOVER = "#97433C"

HEADING = "Georgia"
BODY = "Arial"

def heading(size):
    return (HEADING, size, "bold")

def body(size, weight="normal"):
    return (BODY, size, weight)