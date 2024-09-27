import re


def sanitize_filename(title: str) -> str:
    sanitized_title = re.sub(r"[^a-zA-Z0-9_]", "", title)
    sanitized_title = sanitized_title.replace(" ", "")
    sanitized_title = sanitized_title.strip()[:255]
    return sanitized_title
