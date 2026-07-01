import re


def valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.com$", email.strip().lower()))


def password_errors(password: str) -> list[str]:
    errors = []
    if len(password) < 8:
        errors.append("Password minimal 8 karakter")
    if not re.search(r"[A-Z]", password):
        errors.append("Password harus mengandung huruf kapital")
    if not re.search(r"[a-z]", password):
        errors.append("Password harus mengandung huruf kecil")
    if not re.search(r"\d", password):
        errors.append("Password harus mengandung angka")
    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("Password harus mengandung karakter/simbol")
    return errors


PASSWORD_RULES = [
    "Password minimal 8 karakter",
    "Password harus mengandung huruf kapital",
    "Password harus mengandung huruf kecil",
    "Password harus mengandung angka",
    "Password harus mengandung karakter/simbol",
]
