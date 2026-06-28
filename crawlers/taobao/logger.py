from datetime import datetime


def log_line(message: str) -> str:
    return f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
