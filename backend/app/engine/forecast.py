"""Forecast per (weekday, hour): recency-weighted average of the last 4 weeks."""
from datetime import datetime, timedelta

RECENCY = (4, 3, 2, 1)  # most recent week first


def weekly_forecast(history: list[tuple[datetime, int]], now: datetime) -> dict[tuple[int, int], float]:
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    counts: dict[tuple[int, int], list[int]] = {}
    for ts, _ in history:
        week = (today - ts.replace(hour=0, minute=0)).days - 1
        if 0 <= week < 28:
            key = (ts.weekday(), ts.hour)
            counts.setdefault(key, [0] * 4)[week // 7] += 1
    return {(d, h): sum(c * w for c, w in zip(counts.get((d, h), [0] * 4), RECENCY)) / sum(RECENCY)
            for d in range(7) for h in range(24)}


def busy_threshold(forecast: dict, minimum: float) -> float:
    values = sorted(forecast.values())
    p75 = values[int(0.75 * (len(values) - 1))]
    return max(p75, minimum)


def next_24h(forecast: dict, start: datetime, minimum: float) -> list[dict]:
    threshold = busy_threshold(forecast, minimum)
    out = []
    for i in range(24):
        at = start + timedelta(hours=i)
        expected = forecast[(at.weekday(), at.hour)]
        out.append({"hour": at.hour, "expected": round(expected, 1), "busy": expected >= threshold})
    return out


def is_busy(forecast: dict, at: datetime, minimum: float) -> bool:
    return forecast[(at.weekday(), at.hour)] >= busy_threshold(forecast, minimum)
