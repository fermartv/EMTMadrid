from dataclasses import dataclass

from emt_madrid.domain.stop import Stop


@dataclass(frozen=True)
class NearbyStop:
    """Bus stop found around a point.

    Attributes:
        stop: The bus stop. Its lines have no schedule nor arrivals.
        distance: Meters from the point to the stop.
    """

    stop: Stop
    distance: int
