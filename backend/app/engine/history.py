"""Synthetic order history (illustrative): dinner and late night carry most volume."""
import random
from datetime import datetime, timedelta

HOURLY = {8: 2, 9: 3, 10: 2, 11: 3, 12: 6, 13: 7, 14: 4, 15: 3, 16: 4, 17: 5, 18: 6,
          19: 12, 20: 16, 21: 15, 22: 14, 23: 12, 0: 10, 1: 2}
WEEKDAY = (0.9, 0.9, 1.0, 1.05, 1.2, 1.25, 1.1)  # Mon..Sun
WEEKS = 8


def generate(hostel_id: str, until: datetime, weeks: int = WEEKS, seed: int = 7) -> list[tuple[datetime, int]]:
    rng = random.Random(f"{seed}-{hostel_id}")
    start = (until - timedelta(weeks=weeks)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = until.replace(hour=0, minute=0, second=0, microsecond=0)
    orders = []
    day = start
    while day < end:
        for hour, base in HOURLY.items():
            count = max(0, round(rng.gauss(base * WEEKDAY[day.weekday()], base * 0.12)))
            for _ in range(count):
                value = int(rng.triangular(80, 450, 140))
                orders.append((day.replace(hour=hour, minute=rng.randrange(60)), value))
        day += timedelta(days=1)
    return orders
