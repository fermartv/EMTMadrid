import logging
from typing import Any

from emt_madrid.domain.bike_station import BikeStation
from emt_madrid.domain.emt_repository import EMTRepository
from emt_madrid.domain.exceptions import APIResponseError, StopNotFoundError
from emt_madrid.domain.incident import Incident
from emt_madrid.domain.nearby_stop import NearbyStop
from emt_madrid.domain.stop import Stop
from emt_madrid.infrastructure.api_response import check_response, describe_response
from emt_madrid.infrastructure.emt_api_client import EMTAuthenticatedClient
from emt_madrid.infrastructure.emt_api_endpoints import (
    BiciMAD,
    EndpointBase,
    Lines,
    Stops,
)
from emt_madrid.infrastructure.parsers import (
    parse_arrivals,
    parse_bike_stations,
    parse_incidents,
    parse_nearby_stop,
    parse_nearby_stops,
    parse_stop_detail,
)

_LOGGER = logging.getLogger(__name__)


class EMTAPIRepository(EMTRepository):
    """EMT API repository to retrieve public transport information.

    Every method can raise the exceptions of EMTAuthenticatedClient.exchange,
    besides the ones documented in each of them.
    """

    def __init__(self, emt_authenticated_client: EMTAuthenticatedClient) -> None:
        """Initialize EMTAPIRepository object."""
        self.emt_authenticated_client = emt_authenticated_client

    async def _request(
        self,
        endpoint: EndpointBase,
        subject: str,
        stop_id: int | None = None,
        data: dict[str, Any] | None = None,
        **path_values: float,
    ) -> tuple[str, dict[str, Any]]:
        """Call an endpoint and return the meaning of its code and its response."""
        response = await self.emt_authenticated_client.exchange(
            method=endpoint["method"],
            endpoint=endpoint["endpoint"].format(stop_id=stop_id, **path_values),
            data=data,
        )
        meaning = check_response(response, endpoint["responses"], subject, stop_id)
        return meaning, response

    async def validate_credentials(self) -> None:
        """Log in to check the credentials.

        Raises:
            InvalidCredentialsError: If the email or the password are wrong
        """
        await self.emt_authenticated_client.login()

    async def get_nearby_stops(self, stop_id: int) -> Stop:
        """Get basic information about a bus stop using the ARROUNDSTOP endpoint.

        It lacks the schedule of the lines, but it works for the stops that the
        DETAIL endpoint cannot serve.

        Args:
            stop_id: The ID of the bus stop

        Returns:
            A Stop object whose lines have no schedule

        Raises:
            StopNotFoundError: If the stop does not exist
        """
        _, response = await self._request(
            Stops.ARROUNDSTOP, f"stops near {stop_id}", stop_id
        )
        stop = parse_nearby_stop(stop_id, response)
        if stop is None:
            raise StopNotFoundError(
                stop_id, f"Stop {stop_id} not found. {describe_response(response)}"
            )
        return stop

    async def get_stops_near(
        self, *, latitude: float, longitude: float, radius: int
    ) -> list[NearbyStop]:
        """Get the bus stops around a point, the closest first.

        Args:
            latitude: Latitude of the point
            longitude: Longitude of the point
            radius: Maximum distance in meters

        Returns:
            The stops, whose lines have no schedule. Empty if there are none.
        """
        _, response = await self._request(
            Stops.ARROUNDXY,
            "stops near a point",
            latitude=latitude,
            longitude=longitude,
            radius=radius,
        )
        return parse_nearby_stops(response)

    async def get_stop_info(self, stop_id: int) -> Stop:
        """Get information about a bus stop.

        The DETAIL endpoint fails for the whole stop when any of its lines has no
        schedule for the current type of day. In that case the information comes
        from the ARROUNDSTOP endpoint.

        Args:
            stop_id: The ID of the bus stop

        Returns:
            A Stop object containing the stop information

        Raises:
            StopNotFoundError: If the stop does not exist
            APIResponseError: If the response has no information about the stop
        """
        meaning, response = await self._request(
            Stops.DETAIL, f"stop {stop_id}", stop_id
        )
        if meaning == "detail_not_available":
            return await self.get_nearby_stops(stop_id)

        stop = parse_stop_detail(stop_id, response)
        if stop is None:
            raise APIResponseError(
                f"No information found for stop {stop_id}. {describe_response(response)}"
            )
        return stop

    async def get_arrivals(self, stop: Stop) -> Stop:
        """Get information about arrivals at a specific stop.

        Args:
            stop: The bus stop to get the arrivals for. It is not modified.

        Returns:
            A new Stop object with the buses and the minutes until the next ones of
            each line. Both are empty when there are no upcoming buses.

        Raises:
            StopNotFoundError: If the stop does not exist
        """
        meaning, response = await self._request(
            Stops.ARRIVAL,
            f"arrivals at stop {stop.stop_id}",
            stop.stop_id,
            data={**Stops.ARRIVAL["data"], "stopId": str(stop.stop_id)},
        )
        if meaning == "no_estimations":
            _LOGGER.debug(
                "No arrivals for stop %s. %s", stop.stop_id, describe_response(response)
            )
        return stop.with_arrivals(parse_arrivals(response))

    async def get_incidents(self) -> list[Incident]:
        """Get the service alerts of the whole bus network, including old ones."""
        _, response = await self._request(Lines.INCIDENTS, "incidents")
        return parse_incidents(response)

    async def get_bike_stations(self) -> list[BikeStation]:
        """Get all the BiciMAD stations."""
        _, response = await self._request(BiciMAD.STATIONS, "BiciMAD stations")
        return parse_bike_stations(response)
