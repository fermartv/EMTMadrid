from collections.abc import Iterable
from copy import deepcopy
from datetime import date, datetime

import aiohttp

from emt_madrid.domain.bike_station import BikeStation
from emt_madrid.domain.emt_repository import EMTRepository
from emt_madrid.domain.exceptions import BikeStationNotFoundError
from emt_madrid.domain.incident import Incident, IncidentStatus
from emt_madrid.domain.nearby_stop import NearbyStop
from emt_madrid.domain.stop import Stop
from emt_madrid.infrastructure.emt_api_client import Credentials, EMTAuthenticatedClient
from emt_madrid.infrastructure.emt_api_config import EMTAPIConfig
from emt_madrid.infrastructure.emt_api_repository import EMTAPIRepository
from emt_madrid.infrastructure.http_client import HTTPClient
from emt_madrid.infrastructure.parsing import MADRID


def _now() -> datetime:
    return datetime.now(MADRID)


class EMTAccountClient:
    """
    Client for everything an EMT MobilityLabs account gives access to.

    A single instance serves any number of stops with one login. Every method
    returns new objects, so modifying a result never affects the others.

    Args:
        email: EMT API account email
        password: EMT API account password
        session: aiohttp.ClientSession to use for HTTP requests. The caller owns it
            and must close it.
        repository: Optional data source to use instead of the EMT API

    Every method can raise EMTConnectionError, APILimitExceededError,
    AuthenticationError and APIResponseError. All of them inherit from EMTError.
    """

    def __init__(
        self,
        email: str,
        password: str,
        session: aiohttp.ClientSession,
        *,
        repository: EMTRepository | None = None,
    ) -> None:
        """Initialize the client. It does not make any request."""
        self._repository: EMTRepository = repository or EMTAPIRepository(
            EMTAuthenticatedClient(
                http_client=HTTPClient(config=EMTAPIConfig(), session=session),
                credentials=Credentials(email=email, password=password),
            )
        )
        self._stops: dict[int, tuple[date, Stop]] = {}

    async def validate_credentials(self) -> None:
        """
        Check the email and the password against the API.

        Raises:
            InvalidCredentialsError: If the email or the password are wrong
        """
        await self._repository.validate_credentials()

    async def get_stop(
        self,
        stop_id: int,
        lines: Iterable[str] | None = None,
        *,
        refresh: bool = False,
    ) -> Stop:
        """
        Get the name, location and lines of a bus stop, without arrivals.

        The information is requested once a day, because the schedules and even the
        available details depend on the type of day.

        Args:
            stop_id: ID of the bus stop
            lines: Optional lines to keep. By default, all of them.
            refresh: Whether to request the information again

        Raises:
            StopNotFoundError: If the stop does not exist
            LinesNotFoundError: If any of the lines does not serve the stop
        """
        today = _now().date()
        cached_day, stop = self._stops.get(stop_id, (None, None))
        if stop is None or cached_day != today or refresh:
            stop = await self._repository.get_stop_info(stop_id)
            self._stops[stop_id] = (today, stop)

        stop = deepcopy(stop)
        selected = list(lines or [])
        return stop.select_lines(selected) if selected else stop

    async def get_stops_near(
        self, *, latitude: float, longitude: float, radius: int = 300
    ) -> list[NearbyStop]:
        """
        Get the bus stops around a point, the closest first.

        The coordinates must be named, because swapping them is not an error for the
        API: it would just find no stops.

        Args:
            latitude: Latitude of the point
            longitude: Longitude of the point
            radius: Maximum distance in meters. The city center has around a hundred
                stops within 1000 meters.

        Returns:
            The stops with their distance. Their lines have no schedule. The list is
            empty if there are no stops.
        """
        return await self._repository.get_stops_near(
            latitude=latitude, longitude=longitude, radius=radius
        )

    async def get_arrivals(
        self, stop_id: int, lines: Iterable[str] | None = None
    ) -> Stop:
        """
        Get a bus stop with its upcoming buses.

        Args:
            stop_id: ID of the bus stop
            lines: Optional lines to keep in ``stop_lines``. ``bus_arrivals``
                always has the buses of every line.

        Returns:
            The stop. Without upcoming buses, ``bus_arrivals`` is empty and the
            ``arrival`` of the lines is None.

        Raises:
            StopNotFoundError: If the stop does not exist
            LinesNotFoundError: If any of the lines does not serve the stop
        """
        stop = await self.get_stop(stop_id, lines)
        return await self._repository.get_arrivals(stop)

    async def get_incidents(
        self,
        lines: Iterable[str] | None = None,
        status: IncidentStatus | None = IncidentStatus.ACTIVE,
    ) -> list[Incident]:
        """
        Get the service alerts of the bus network.

        Args:
            lines: Optional lines to look for. By default, all of them.
            status: Validity to look for, by default the alerts in force right now.
                None returns all of them, including the ones already finished.
        """
        incidents = await self._repository.get_incidents()
        if lines is not None:
            wanted = [str(line) for line in lines]
            incidents = [
                incident
                for incident in incidents
                if any(incident.affects(line) for line in wanted)
            ]
        if status is not None:
            now = _now()
            incidents = [
                incident for incident in incidents if incident.status_at(now) is status
            ]
        return incidents

    async def get_bike_stations(self) -> list[BikeStation]:
        """Get all the BiciMAD stations with their bikes and free docks."""
        return await self._repository.get_bike_stations()

    async def get_bike_station(self, number: str | int) -> BikeStation:
        """
        Get a BiciMAD station by the number shown at the station.

        Args:
            number: Public number, which can have letters ("25A")

        Raises:
            BikeStationNotFoundError: If no station has that number
        """
        wanted = str(number).strip().upper()
        for station in await self.get_bike_stations():
            if station.number.upper() == wanted:
                return station
        raise BikeStationNotFoundError(wanted)
