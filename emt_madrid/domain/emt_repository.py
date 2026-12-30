from abc import ABC, abstractmethod

from emt_madrid.domain.bike_station import BikeStation
from emt_madrid.domain.incident import Incident
from emt_madrid.domain.nearby_stop import NearbyStop
from emt_madrid.domain.stop import Stop


class EMTRepository(ABC):
    """EMT repository interface."""

    @abstractmethod
    async def validate_credentials(self) -> None:
        """Check the credentials of the account."""
        raise NotImplementedError

    @abstractmethod
    async def get_stop_info(self, stop_id: int) -> Stop:
        """Get information about a bus stop."""
        raise NotImplementedError

    @abstractmethod
    async def get_nearby_stops(self, stop_id: int) -> Stop:
        """Get basic information about a bus stop from the nearby stops search."""
        raise NotImplementedError

    @abstractmethod
    async def get_stops_near(
        self, *, latitude: float, longitude: float, radius: int
    ) -> list[NearbyStop]:
        """Get the bus stops around a point, the closest first."""
        raise NotImplementedError

    @abstractmethod
    async def get_arrivals(self, stop: Stop) -> Stop:
        """Get information about arrivals at a specific stop."""
        raise NotImplementedError

    @abstractmethod
    async def get_incidents(self) -> list[Incident]:
        """Get the service alerts of the whole bus network."""
        raise NotImplementedError

    @abstractmethod
    async def get_bike_stations(self) -> list[BikeStation]:
        """Get all the BiciMAD stations."""
        raise NotImplementedError
