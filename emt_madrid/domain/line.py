from dataclasses import dataclass
from datetime import time

from emt_madrid.domain.day_type import DayType


@dataclass
class Line:
    """Bus line information."""

    line_number: str
    origin: str
    destination: str
    max_frequency: int | None = None
    min_frequency: int | None = None
    start_time: time | None = None
    end_time: time | None = None
    day_type: DayType | None = None
    arrival: int | None = None
    next_arrival: int | None = None

    def __str__(self) -> str:
        """Return a string representation of the line."""
        return f"Line {self.line_number}: {self.origin} → {self.destination} - {self.arrival} min - {self.next_arrival} min"
