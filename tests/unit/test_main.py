"""Unit tests for the main module."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import ClientSession

from emt_madrid import LinesNotFoundError
from emt_madrid.domain.emt_repository import EMTRepository
from emt_madrid.main import EMTClient
from tests.unit.test_data import TestData


class TestEMTClient:
    """Test cases for the EMTClient class."""

    @pytest.fixture
    def repository(self) -> AsyncMock:
        """Create a data source with a stop served by three lines."""
        repository = AsyncMock(spec=EMTRepository)
        repository.get_stop_info.return_value = TestData.a_stop(
            line_numbers=["1", "2", "3"]
        )
        repository.get_arrivals.side_effect = lambda stop: stop.with_arrivals(
            [TestData.a_bus_arrival(line="1", estimate_arrive_sec=120)]
        )
        return repository

    @pytest.fixture
    def emt_client(self, repository: AsyncMock) -> EMTClient:
        """Create an EMTClient instance for testing."""
        return EMTClient(
            email="test@example.com",
            password="testpass",
            stop_id=123,
            session=MagicMock(spec=ClientSession),
            lines=["1", "2"],
            repository=repository,
        )

    async def test_get_stop_info_returns_the_requested_lines(self, emt_client) -> None:
        """get_stop_info returns the stop provided by the repository."""
        stop = await emt_client.get_stop_info()

        assert stop == TestData.a_stop(line_numbers=["1", "2"])

    async def test_get_stop_info_always_asks_the_repository(
        self, emt_client, repository
    ) -> None:
        """get_stop_info is the way to refresh the information of the stop."""
        await emt_client.get_stop_info()
        await emt_client.get_stop_info()

        assert repository.get_stop_info.await_count == 2

    async def test_get_arrivals_does_not_need_a_previous_call(self, emt_client) -> None:
        """get_arrivals loads the stop info first when no stop is loaded yet."""
        stop = await emt_client.get_arrivals()

        assert [line.arrival for line in stop.stop_lines] == [2, None]

    async def test_get_arrivals_reuses_loaded_stop(
        self, emt_client, repository
    ) -> None:
        """get_arrivals reuses the loaded stop without fetching it again."""
        await emt_client.get_stop_info()
        await emt_client.get_arrivals()
        await emt_client.get_arrivals()

        repository.get_stop_info.assert_awaited_once_with(123)

    async def test_unknown_line(self, repository) -> None:
        """The error names the lines that do not serve the stop."""
        client = EMTClient(
            "test@example.com",
            "testpass",
            123,
            MagicMock(spec=ClientSession),
            ["1", "9"],
            repository=repository,
        )

        with pytest.raises(LinesNotFoundError) as error:
            await client.get_arrivals()

        assert error.value.lines == ["9"]
