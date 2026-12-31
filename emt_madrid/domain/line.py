from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import time

from emt_madrid.domain.bus_arrival import BusArrival
from emt_madrid.domain.day_type import DayType


@dataclass(frozen=True)
class Line:
    """Bus line information at a stop.

    Attributes:
        line_number: Public line code, as shown on the bus ("77", "N5").
        origin: Terminus where the buses that pass by this stop come from.
        destination: Terminus where they are heading to.
        max_frequency: Maximum minutes between buses.
        min_frequency: Minimum minutes between buses.
        start_time: Time of the first service.
        end_time: Time of the last service. It is earlier than ``start_time`` when
            the service ends after midnight.
        day_type: Kind of day the schedule applies to.
        arrival: Minutes until the next bus.
        next_arrival: Minutes until the bus after that one.

    The schedule fields are None when the API does not provide them. The arrivals are
    None when there is no bus or it is too far away to have an estimate; the buses of
    the stop tell both cases apart with ``BusArrival.is_beyond_horizon``.
    """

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

    def with_arrivals(self, bus_arrivals: Iterable[BusArrival]) -> "Line":
        """Return a copy of the line with the minutes until its next two buses."""
        minutes = sorted(
            bus.estimate_arrive_min
            for bus in bus_arrivals
            if bus.line == self.line_number and bus.estimate_arrive_min is not None
        )
        return replace(
            self,
            arrival=minutes[0] if minutes else None,
            next_arrival=minutes[1] if len(minutes) > 1 else None,
        )

    def __str__(self) -> str:
        """Return a string representation of the line."""
        return f"Line {self.line_number}: {self.origin} → {self.destination} - {self.arrival} min - {self.next_arrival} min"
