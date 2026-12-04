from datetime import date, datetime
# date returtns the day whereas datetime returns the day + hours like 2026-11-12 10:22

class HotelError(Exception):
    pass

def parse_date(text):
    if isinstance(text, date):
        return text
    return datetime.strptime(str(text).strip(), "%Y-%m-%d").date()