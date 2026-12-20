"""Live formatting for phone and payment entries."""
import re

from services.phone import PHONE_COUNTRY_DETAILS


def format_digits(value, groups, limit):
    """The final group takes any remaining digits up to the field limit."""
    digits = re.sub(r"[^0-9]", "", value)[:limit]
    parts = []
    for size in groups:
        if len(digits) <= size:
            break
        parts.append(digits[:size])
        digits = digits[size:]
    return " ".join([*parts, digits])


def format_phone(value, country_option=None):
    """Booking has a separate country selector. The edit form includes the dial code."""
    number = re.sub(r"[^0-9]", "", value)
    if value.lstrip().startswith("+"):
        number = "+" + number
    if country_option:
        country = PHONE_COUNTRY_DETAILS[country_option]
        if number.startswith("+") and not number.startswith(country["dial_code"]):
            return ""
    else:
        country = next(
            (item for item in PHONE_COUNTRY_DETAILS.values() if number.startswith(item["dial_code"])),
            None,
        )
        if not country:
            prefix = "+" if number.startswith("+") else ""
            return prefix + format_digits(number, (3, 3, 3, 3), 15)

    code = country["dial_code"]
    groups = [len(part) for part in country["example"].split()]
    local = format_digits(number.removeprefix(code), groups[:-1], country["maximum_digits"])
    return local if country_option else f"{code} {local}".rstrip()


def bind_number_input(field, formatter):
    """Format typing and paste after Tk finishes editing, preserving the cursor."""
    def refresh():
        value = field.get()
        formatted = formatter(value)
        if formatted == value:
            return
        cursor = len(formatter(value[:field.index("insert")]))
        field.delete(0, "end")
        if formatted:
            field.insert(0, formatted)
            field.icursor(cursor)

    def validate(proposed, action, inserted, index):
        # CustomTkinter inserts the placeholder into the underlying Tk entry.
        if not proposed or proposed == field.cget("placeholder_text"):
            return True
        formatted = formatter(proposed)
        if action == "1":
            if not formatted:
                return False
            # A paste at the end can be clipped. In the middle, protect the existing suffix.
            if len(inserted) == 1 or int(index) < len(field.get()):
                digits = re.sub(r"[^0-9]", "", proposed)
                if len(digits) > len(re.sub(r"[^0-9]", "", formatted)):
                    return False
        if formatted != proposed:
            field.after_idle(refresh)
        return True

    def skip_space(event):
        if field.select_present():
            return
        cursor = field.index("insert")
        value = field.get()
        if event.keysym == "BackSpace" and cursor > 0 and value[cursor - 1] == " ":
            field.icursor(cursor - 1)
        elif event.keysym == "Delete" and value[cursor:cursor + 1] == " ":
            field.icursor(cursor + 1)

    field.configure(
        validate="key", validatecommand=(field.register(validate), "%P", "%d", "%S", "%i")
    )
    field.bind("<BackSpace>", skip_space)
    field.bind("<Delete>", skip_space)
    return refresh
