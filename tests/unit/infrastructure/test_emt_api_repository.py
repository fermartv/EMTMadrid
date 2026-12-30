import copy
import logging
import unittest.mock

import aiohttp
import pytest

from emt_madrid.domain.exceptions import (
    APILimitExceededError,
    APIResponseError,
    ArrivalsNotFoundError,
    EMTConnectionError,
    StopNotFoundError,
)
from emt_madrid.infrastructure.emt_api_repository import EMTAPIRepository
from tests.unit.infrastructure.fixtures.test_get_arrivals_fixture import (
    STOP_GET_ARRIVALS_EMPTY_RESPONSE,
    STOP_GET_ARRIVALS_LIMIT_EXCEEDED_RESPONSE,
    STOP_GET_ARRIVALS_NO_DATA_RESPONSE,
    STOP_GET_ARRIVALS_NO_ESTIMATIONS_RESPONSE,
    STOP_GET_ARRIVALS_NOT_FOUND_RESPONSE,
    STOP_GET_ARRIVALS_OK,
    STOP_GET_ARRIVALS_OK_RESPONSE,
    STOP_GET_ARRIVALS_UNKNOWN_CODE_RESPONSE,
)
from tests.unit.infrastructure.fixtures.test_get_nearby_stops_fixture import (
    GET_NEARBY_STOPS_NO_DATA_RESPONSE,
    GET_NEARBY_STOPS_NOT_FOUND_RESPONSE,
    GET_NEARBY_STOPS_OK,
    GET_NEARBY_STOPS_OK_RESPONSE,
)
from tests.unit.infrastructure.fixtures.test_stop_get_info_fixture import (
    STOP_GET_INFO_DETAIL_NOT_AVAILABLE_RESPONSE,
    STOP_GET_INFO_NO_DATA_RESPONSE,
    STOP_GET_INFO_NOT_FOUND_RESPONSE,
    STOP_GET_INFO_OK,
    STOP_GET_INFO_OK_RESPONSE,
)


class FakeEMTAuthenticatedClient:
    def __init__(self, response: dict | None = None) -> None:
        self._response: dict | None = response

    async def exchange(
        self, method: str, endpoint: str, data: dict | None = None
    ) -> dict:
        if self._response is None:
            return {}
        return self._response


class TestStopGetInfo:
    @pytest.mark.asyncio
    async def test_get_stop_info(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(STOP_GET_INFO_OK_RESPONSE)
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        stop = await emt_api_repository.get_stop_info(STOP_GET_INFO_OK.stop_id)

        assert stop == STOP_GET_INFO_OK

    @pytest.mark.asyncio
    async def test_get_stop_info_not_found(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_INFO_NOT_FOUND_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(StopNotFoundError):
            await emt_api_repository.get_stop_info(STOP_GET_INFO_OK.stop_id)

    @pytest.mark.asyncio
    async def test_get_stop_info_detail_not_available(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_INFO_DETAIL_NOT_AVAILABLE_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with unittest.mock.patch.object(
            emt_api_repository, "get_nearby_stops"
        ) as mock_get_nearby_stops:
            await emt_api_repository.get_stop_info(STOP_GET_INFO_OK.stop_id)
            mock_get_nearby_stops.assert_called_once_with(STOP_GET_INFO_OK.stop_id)

    @pytest.mark.asyncio
    async def test_get_stop_info_no_response(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient()
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(APIResponseError):
            await emt_api_repository.get_stop_info(STOP_GET_INFO_OK.stop_id)

    @pytest.mark.asyncio
    async def test_get_stop_info_no_data(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_INFO_NO_DATA_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(APIResponseError):
            await emt_api_repository.get_stop_info(STOP_GET_INFO_OK.stop_id)


class TestGetNearbyStops:
    @pytest.mark.asyncio
    async def test_get_nearby_stops(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            GET_NEARBY_STOPS_OK_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        stop = await emt_api_repository.get_nearby_stops(GET_NEARBY_STOPS_OK.stop_id)

        assert stop == GET_NEARBY_STOPS_OK

    @pytest.mark.asyncio
    async def test_get_nearby_stops_not_found(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            GET_NEARBY_STOPS_NOT_FOUND_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(StopNotFoundError):
            await emt_api_repository.get_nearby_stops(GET_NEARBY_STOPS_OK.stop_id)

    @pytest.mark.asyncio
    async def test_get_nearby_stops_no_response(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient()
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(APIResponseError):
            await emt_api_repository.get_nearby_stops(GET_NEARBY_STOPS_OK.stop_id)

    @pytest.mark.asyncio
    async def test_get_nearby_stops_no_data(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            GET_NEARBY_STOPS_NO_DATA_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(StopNotFoundError):
            await emt_api_repository.get_nearby_stops(GET_NEARBY_STOPS_OK.stop_id)


class TestGetArrivals:
    @pytest.mark.asyncio
    async def test_get_arrivals(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_OK_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        stop = await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

        assert stop == STOP_GET_ARRIVALS_OK

    @pytest.mark.asyncio
    async def test_get_arrivals_empty_returns_stop_without_arrivals(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_EMPTY_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        stop = await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

        assert stop.bus_arrivals == []
        for line in stop.stop_lines:
            assert line.arrival is None
            assert line.next_arrival is None

    @pytest.mark.asyncio
    async def test_get_arrivals_stop_not_found(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_NOT_FOUND_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(StopNotFoundError):
            await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

    @pytest.mark.asyncio
    async def test_get_arrivals_no_response(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient()
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(APIResponseError):
            await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

    @pytest.mark.asyncio
    async def test_get_arrivals_no_data(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_NO_DATA_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        stop = await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

        assert stop.bus_arrivals == []
        for line in stop.stop_lines:
            assert line.arrival is None
            assert line.next_arrival is None

    @pytest.mark.asyncio
    async def test_get_arrivals_limit_exceeded(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_LIMIT_EXCEEDED_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(APILimitExceededError):
            await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

    @pytest.mark.asyncio
    async def test_get_arrivals_unknown_code(self) -> None:
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_UNKNOWN_CODE_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with pytest.raises(APIResponseError) as exc_info:
            await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

        assert "99" in str(exc_info.value)
        assert not isinstance(exc_info.value, ArrivalsNotFoundError)

    @pytest.mark.asyncio
    async def test_get_arrivals_connection_error(self) -> None:
        original_error = aiohttp.ClientError("connection refused")
        emt_authenticated_client = unittest.mock.AsyncMock()
        emt_authenticated_client.exchange = unittest.mock.AsyncMock(
            side_effect=original_error
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)

        with pytest.raises(EMTConnectionError) as exc_info:
            await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

        assert exc_info.value.__cause__ is original_error

    @pytest.mark.asyncio
    async def test_get_arrivals_invalid_json(self) -> None:
        emt_authenticated_client = unittest.mock.AsyncMock()
        emt_authenticated_client.exchange = unittest.mock.AsyncMock(
            return_value="<html><body>502 Bad Gateway</body></html>"
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)

        with pytest.raises(APIResponseError) as exc_info:
            await emt_api_repository.get_arrivals(STOP_GET_INFO_OK)

        assert not isinstance(exc_info.value, ArrivalsNotFoundError)

    @pytest.mark.asyncio
    async def test_get_arrivals_no_estimations_clears_previous_arrivals(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        previous_stop = copy.deepcopy(STOP_GET_ARRIVALS_OK)
        assert previous_stop.bus_arrivals
        emt_authenticated_client = FakeEMTAuthenticatedClient(
            STOP_GET_ARRIVALS_NO_ESTIMATIONS_RESPONSE
        )
        emt_api_repository = EMTAPIRepository(emt_authenticated_client)  # type: ignore

        with caplog.at_level(logging.DEBUG, logger="emt_madrid"):
            stop = await emt_api_repository.get_arrivals(previous_stop)

        assert stop.bus_arrivals == []
        for line in stop.stop_lines:
            assert line.arrival is None
            assert line.next_arrival is None
        assert "No estimations found" in caplog.text


class TestErrorDescription:
    """The API description must reach the exception message."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "method", ["get_arrivals", "get_stop_info", "get_nearby_stops"]
    )
    @pytest.mark.parametrize(
        ("extra", "expected"),
        [
            ({"description": "texto de prueba"}, "Code: 99. texto de prueba"),
            (
                {"description": [{"ES": "texto"}, {"EN": "text"}]},
                "Code: 99. texto / text",
            ),
            ({}, "Code: 99"),
        ],
        ids=["text", "list", "missing"],
    )
    async def test_description_in_message(
        self, method: str, extra: dict, expected: str
    ) -> None:
        response = {"code": "99", "data": [], **extra}
        emt_api_repository = EMTAPIRepository(
            FakeEMTAuthenticatedClient(response)  # type: ignore
        )
        argument = (
            copy.deepcopy(STOP_GET_INFO_OK)
            if method == "get_arrivals"
            else STOP_GET_INFO_OK.stop_id
        )

        with pytest.raises(APIResponseError) as exc_info:
            await getattr(emt_api_repository, method)(argument)

        assert str(exc_info.value).endswith(expected)

    @pytest.mark.asyncio
    async def test_token_is_redacted(self) -> None:
        token = "3bd5855a-ed3d-41d5-8b4b-182726f86031"
        response = {"code": "99", "description": f"Error with token: {token}"}
        emt_api_repository = EMTAPIRepository(
            FakeEMTAuthenticatedClient(response)  # type: ignore
        )

        with pytest.raises(APIResponseError) as exc_info:
            await emt_api_repository.get_arrivals(copy.deepcopy(STOP_GET_INFO_OK))

        assert token not in str(exc_info.value)
        assert "Error with token: ***" in str(exc_info.value)
