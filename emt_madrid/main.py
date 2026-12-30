import aiohttp

from emt_madrid.account import EMTAccountClient
from emt_madrid.domain.emt_repository import EMTRepository
from emt_madrid.domain.stop import Stop


class EMTClient:
    """
    EMT client to retrieve the information and arrival times of one bus stop.

    To follow several stops, use a single EMTAccountClient: they will share the
    login.

    Args:
        email: EMT API account email
        password: EMT API account password
        stop_id: ID of the bus stop to monitor
        session: aiohttp.ClientSession to use for HTTP requests
        lines: Optional list of bus lines to filter
        repository: Optional data source to use instead of the EMT API

    Methods:
        get_stop_info: Get information about the stop
        get_arrivals: Get information about arrivals at the stop
    """

    def __init__(
        self,
        email: str,
        password: str,
        stop_id: int,
        session: aiohttp.ClientSession,
        lines: list[str] | None = None,
        *,
        repository: EMTRepository | None = None,
    ) -> None:
        """Initialize EMT client."""
        self._stop_id: int = stop_id
        self._lines: list[str] | None = lines
        self._account = EMTAccountClient(
            email, password, session, repository=repository
        )

    async def get_stop_info(self) -> Stop:
        """
        Get information about a bus stop. It always asks the API.

        Returns:
            A Stop object containing the stop information

        Raises:
            StopNotFoundError: If the stop does not exist
            LinesNotFoundError: If any of the lines does not serve the stop
            EMTError: Base class of any other error, see the README
        """
        return await self._account.get_stop(self._stop_id, self._lines, refresh=True)

    async def get_arrivals(self) -> Stop:
        """
        Get information about arrivals at a specific stop.

        Returns:
            A new Stop object with arrival information for each line

        Raises:
            StopNotFoundError: If the stop does not exist
            LinesNotFoundError: If any of the lines does not serve the stop
            EMTError: Base class of any other error, see the README
        """
        return await self._account.get_arrivals(self._stop_id, self._lines)
