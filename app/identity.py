import re


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email):
        raise ValueError("Invalid email")
    return email


def normalize_phone(value: str) -> str:
    number = re.sub(r"[\s().-]", "", value)
    if re.fullmatch(r"[6-9][0-9]{9}", number):
        return "+91" + number
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", number):
        raise ValueError("Use +country code or ten-digit Indian mobile")
    return number
