from __future__ import annotations

from datetime import datetime

def minutes_to_hm_text(total_minutes: int | float | None) -> str:
    from i18n import tr

    total = max(0, int(total_minutes or 0))
    hours, minutes = divmod(total, 60)
    if hours and minutes:
        return tr("time.both", h=hours, m=minutes)
    if hours:
        return tr("time.hours", h=hours)
    return tr("time.minutes", m=minutes)


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def parse_hhmm(text: str) -> tuple[int, int] | None:
    try:
        hour_text, minute_text = text.strip().split(":")
        hour, minute = int(hour_text), int(minute_text)
    except (ValueError, AttributeError):
        return None
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return hour, minute
    return None
