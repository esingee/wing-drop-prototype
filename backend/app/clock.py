"""Simulated clock. All engine logic uses this, never system time."""
import time
from datetime import datetime, timedelta

DEMO_START = datetime(2026, 12, 17, 22, 28)  # a Thursday
SPEEDS = (1, 10, 60)


class Clock:
    def __init__(self, start: datetime = DEMO_START, speed: int = 1, monotonic=time.monotonic):
        self._mono = monotonic
        self.speed = speed
        self._base = start
        self._anchor = monotonic()

    def now(self) -> datetime:
        return self._base + timedelta(seconds=(self._mono() - self._anchor) * self.speed)

    def jump_to(self, when: datetime) -> None:
        self._base, self._anchor = when, self._mono()

    def set_speed(self, speed: int) -> None:
        if speed not in SPEEDS:
            raise ValueError(f"speed must be one of {SPEEDS}")
        self.jump_to(self.now())
        self.speed = speed
