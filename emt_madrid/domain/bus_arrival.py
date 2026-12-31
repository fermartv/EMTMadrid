from dataclasses import dataclass

BEYOND_HORIZON_SECONDS = frozenset({888888, 999999})


@dataclass(frozen=True)
class BusArrival:
    """Real-time bus arrival information with GPS coordinates.

    Attributes:
        line: The bus line number.
        bus_id: Unique identifier for the bus vehicle.
        destination: The bus destination stop.
        coordinates: GPS coordinates of the bus as [longitude, latitude], or an
            empty list when the API does not know the position.
        estimate_arrive_sec: Estimated time until arrival at the stop in seconds.
            The API sends 999999, or 888888 for night lines, when it only knows
            that the bus is far away; see ``is_beyond_horizon``.
        distance_bus: Distance from the bus to the stop in meters. The API
            sometimes sends negative values.
        is_head: Whether this bus is the head of the line.
        deviation: Route deviation in seconds (0 if on schedule).
        position_type_bus: Position type indicator from the API.
    """

    line: str
    bus_id: int
    destination: str
    coordinates: list[float]
    estimate_arrive_sec: int | None = None
    distance_bus: int | None = None
    is_head: bool = False
    deviation: int = 0
    position_type_bus: str = "0"

    @property
    def is_beyond_horizon(self) -> bool:
        """Whether the bus is too far away for the API to estimate its arrival.

        It means more than 45 minutes, or more than 90 for night lines.
        """
        return self.estimate_arrive_sec in BEYOND_HORIZON_SECONDS

    @property
    def estimate_arrive_min(self) -> int | None:
        """Whole minutes until arrival, or None if the API gives no estimate."""
        if self.estimate_arrive_sec is None or self.is_beyond_horizon:
            return None
        return self.estimate_arrive_sec // 60

    def __str__(self) -> str:
        """Return a string representation of the bus arrival."""
        return f"Bus {self.bus_id} (Line {self.line}) → {self.destination} in {self.estimate_arrive_sec}s at {self.coordinates}"
