"""Local optional study goals and calendar-week analytics."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json

DAYS = {"daily": 1, "weekly": 7, "monthly": 30}
KEY = "study.goal.v1"


def parse_goal(period: str, hours: object) -> dict[str, int | str]:
    if period not in DAYS:
        raise ValueError("Invalid period")
    try:
        value = Decimal(str(hours).strip().replace("٫", ".").replace(",", "."))
        if not value.is_finite() or not 0 < value <= 24 * DAYS[period]:
            raise ValueError("Invalid hours")
        minutes = round(value * 60)
        if minutes < 1:
            raise ValueError("Minimum one minute")
        return {"period": period, "minutes": int(minutes)}
    except (InvalidOperation, OverflowError, TypeError) as exc:
        raise ValueError("Invalid hours") from exc


def load_goal(db):
    try:
        raw = db.get_setting(KEY, "null")
        goal = json.loads(raw or "null")
        if (
            goal
            and goal.get("period") in DAYS
            and type(goal.get("minutes")) is int
            and 0 < goal["minutes"] <= 1440 * DAYS[goal["period"]]
        ):
            return goal
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def save_goal(db, goal) -> None:
    db.set_setting(KEY, json.dumps(goal, ensure_ascii=False))


def target(goal, period: str) -> Fraction:
    return Fraction(int(goal["minutes"]) * DAYS[period], DAYS[goal["period"]])


def week_rows(db, start: date, end: date, goal):
    """Return intersecting Monday-Sunday weeks and their actual achievement."""
    end = min(end, date.today())
    if start > end:
        return []
    cursor = start - timedelta(days=start.weekday())
    totals_end = min(date.today(), end + timedelta(days=6 - end.weekday()))
    totals = db.get_daily_totals(cursor.isoformat(), totals_end.isoformat())
    rows = []
    expected = float(target(goal, "weekly"))
    while cursor <= end:
        finish = cursor + timedelta(days=6)
        actual = sum(
            int(totals.get((cursor + timedelta(days=i)).isoformat(), 0))
            for i in range(7)
        )
        rows.append(
            (
                cursor,
                finish,
                actual,
                expected,
                float(actual / expected * 100) if expected else 0.0,
                finish >= date.today(),
            )
        )
        cursor += timedelta(days=7)
    return rows


def trend_series(db, start: date, end: date):
    """Daily values for short ranges; weekly averages for long ranges."""
    end = min(end, date.today())
    if start > end:
        return []
    totals = db.get_daily_totals(start.isoformat(), end.isoformat())
    count = (end - start).days + 1
    step = max(1, ((count + 209) // 210) * 7) if count > 31 else 1
    result = []
    cursor = start
    while cursor <= end:
        n = min(step, (end - cursor).days + 1)
        value = sum(
            int(totals.get((cursor + timedelta(days=i)).isoformat(), 0))
            for i in range(n)
        ) / n / 60
        result.append((cursor, value))
        cursor += timedelta(days=n)
    return result


def trend_direction(series) -> str:
    if len(series) < 2:
        return "insufficient"
    n = len(series)
    x_mean = (n - 1) / 2
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    slope = sum(
        (i - x_mean) * value for i, (_day, value) in enumerate(series)
    ) / denominator if denominator else 0
    return "up" if slope > 1e-9 else "down" if slope < -1e-9 else "flat"
