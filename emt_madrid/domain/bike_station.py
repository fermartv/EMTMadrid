from dataclasses import dataclass


@dataclass(frozen=True)
class BikeStation:
    """BiciMAD station with its real-time occupancy.

    Attributes:
        station_id: Internal identifier. It is not the number users know.
        number: Public number shown at the station. It can have letters ("25A").
        name: Station name.
        address: Postal address.
        coordinates: GPS coordinates as [longitude, latitude].
        bikes: Bikes docked at the station.
        free_bases: Free docks. Do not derive it from ``total_bases - bikes``: the
            API figures do not add up in most stations.
        total_bases: Total number of docks.
        is_available: Whether the station is in service. When it is not, the API
            reports 0 bikes and 0 free docks.
    """

    station_id: int
    number: str
    name: str
    address: str
    coordinates: list[float]
    bikes: int
    free_bases: int
    total_bases: int
    is_available: bool
