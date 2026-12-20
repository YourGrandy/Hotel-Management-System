"""Admin login shared by the desktop admin panel, Jarvis and the API (HTTP Basic)."""

ADMIN_USERNAME = "Arsenii"
ADMIN_PASSWORD_HASH = "67"


def check_login(username: str, password: str) -> bool:
    return username.strip() == ADMIN_USERNAME and password.strip() == ADMIN_PASSWORD_HASH
