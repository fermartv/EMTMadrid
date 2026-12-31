"""Facts about the upcoming buses of a stop."""

import pytest

from emt_madrid import (
    APIResponseError,
    BusArrival,
    EMTAccountClient,
    EMTClient,
    InvalidCredentialsError,
    StopNotFoundError,
)
from tests.contract.fake_emt_api import (
    LOGIN,
    FakeEMTAPI,
    Reply,
    arrival,
    arrives,
    arrives_with,
    detail,
    load,
)

NO_ESTIMATIONS = {
    "code": "01",
    "description": "No estimations found (lapsed: 129 millsecs)",
    "data": [{"Arrive": [], "StopInfo": [], "ExtraInfo": [], "Incident": {}}],
}


@pytest.fixture(autouse=True)
def stop_72(api: FakeEMTAPI) -> None:
    api.reply(detail(72), load("detail_ok"))


async def test_request(api: FakeEMTAPI, account: EMTAccountClient) -> None:
    """It is a POST, and the body repeats the stop of the URL."""
    api.reply(arrives(72), load("arrives_ok"))

    await account.get_arrivals(72)

    [request] = api.requests[arrives(72)]
    assert request.method == "POST"
    assert request.body == {"stopId": "72", "Text_EstimationsRequired_YN": "Y"}


async def test_two_next_buses_of_each_line(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Estimates are in seconds. Lines without buses, like N22, have no arrival."""
    api.reply(arrives(72), load("arrives_ok"))

    stop = await account.get_arrivals(72)

    minutes = {
        line.line_number: (line.arrival, line.next_arrival) for line in stop.stop_lines
    }
    assert minutes["27"] == (0, 4)
    assert minutes["37"] == (11, 23)
    assert minutes["C03"] == (9, None)
    assert minutes["N22"] == (None, None)


async def test_bus_information(api: FakeEMTAPI, account: EMTAccountClient) -> None:
    api.reply(arrives(72), arrives_with(arrival()))

    stop = await account.get_arrivals(72)

    assert stop.bus_arrivals == [
        BusArrival(
            line="27",
            bus_id=532,
            destination="PLAZA CASTILLA",
            coordinates=[-3.6929, 40.4186],
            estimate_arrive_sec=125,
            distance_bus=25,
        )
    ]
    assert stop.bus_arrivals[0].estimate_arrive_min == 2


async def test_two_buses_in_the_same_minute_are_two_buses(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(
        arrives(72),
        arrives_with(
            arrival(bus=3, estimateArrive=600),
            arrival(bus=2, estimateArrive=70),
            arrival(bus=1, estimateArrive=62),
        ),
    )

    [line] = (await account.get_arrivals(72, ["27"])).stop_lines

    assert (line.arrival, line.next_arrival) == (1, 1)


@pytest.mark.parametrize("estimate", [999999, 888888])
async def test_values_that_mean_too_far_away(
    api: FakeEMTAPI, account: EMTAccountClient, estimate: int
) -> None:
    """They are not real estimates. 888888 was seen in the night line N14."""
    api.reply(arrives(72), arrives_with(arrival(estimateArrive=estimate)))

    [bus] = (await account.get_arrivals(72)).bus_arrivals

    assert bus.is_beyond_horizon
    assert bus.estimate_arrive_min is None


async def test_next_lap_of_a_night_bus_is_not_an_arrival_of_the_line(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Seen in stop 1184 with line N14: the same bus comes twice."""
    api.reply(
        arrives(72),
        arrives_with(
            arrival(bus=5627, estimateArrive=3410, DistanceBus=393),
            arrival(bus=5627, estimateArrive=888888, DistanceBus=398),
        ),
    )

    stop = await account.get_arrivals(72, ["27"])

    [line] = stop.stop_lines
    assert (line.arrival, line.next_arrival) == (56, None)
    assert len(stop.bus_arrivals) == 2


async def test_buses_too_far_away_do_not_count_as_arrivals_of_the_line(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(
        arrives(72),
        arrives_with(
            arrival(bus=1, estimateArrive=999999),
            arrival(bus=2, estimateArrive=300),
        ),
    )

    stop = await account.get_arrivals(72, ["27"])

    [line] = stop.stop_lines
    assert (line.arrival, line.next_arrival) == (5, None)
    assert len(stop.bus_arrivals) == 2


async def test_no_estimations_is_not_an_error(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Code 01, undocumented. Usual at night, and it clears the previous buses."""
    api.reply(arrives(72), load("arrives_ok"), NO_ESTIMATIONS)
    assert (await account.get_arrivals(72)).bus_arrivals

    stop = await account.get_arrivals(72)

    assert stop.bus_arrivals == []
    assert all(line.arrival is None for line in stop.stop_lines)


@pytest.mark.parametrize(
    "response",
    [
        arrives_with(),
        {"code": "00"},
        {"code": "00", "data": []},
        {"code": "00", "data": [{"Arrive": None}]},
    ],
    ids=["empty", "no-data-field", "empty-data", "null"],
)
async def test_success_without_buses(
    api: FakeEMTAPI, account: EMTAccountClient, response: dict
) -> None:
    api.reply(arrives(72), response)

    assert (await account.get_arrivals(72)).bus_arrivals == []


async def test_code_80_is_a_stop_that_does_not_exist(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """With HTTP 200. Other endpoints use the same code for a rejected token."""
    api.reply(arrives(72), load("arrives_stop_not_found"))

    with pytest.raises(StopNotFoundError) as error:
        await account.get_arrivals(72)

    assert error.value.stop_id == 72
    assert "Bus Stop disabled or not exists" in str(error.value)
    assert len(api.requests[LOGIN]) == 1


async def test_code_80_is_also_a_rejected_token(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """In that case it comes with HTTP 401 and another description."""
    api.reply(arrives(72), Reply(load("token_rejected"), 401), arrives_with(arrival()))

    assert (await account.get_arrivals(72)).bus_arrivals
    assert len(api.requests[LOGIN]) == 2


class TestUnexpectedData:
    """A strange value costs as little information as possible."""

    @pytest.mark.parametrize(
        ("changes", "attribute", "expected"),
        [
            ({"geometry": None}, "coordinates", []),
            ({"geometry": {"coordinates": [0, 0]}}, "coordinates", []),
            ({"geometry": {"coordinates": ["x", 1]}}, "coordinates", []),
            ({"estimateArrive": None}, "estimate_arrive_sec", None),
            ({"DistanceBus": None}, "distance_bus", None),
            ({"DistanceBus": -12}, "distance_bus", -12),
            ({"DistanceBus": 10**400}, "distance_bus", None),
            ({"geometry": {"coordinates": [10**400, 1]}}, "coordinates", []),
            ({"isHead": True}, "is_head", True),
            ({"isHead": "True"}, "is_head", True),
            ({"bus": "4849"}, "bus_id", 4849),
            ({"destination": None}, "destination", ""),
        ],
    )
    async def test_bus_is_kept(
        self,
        api: FakeEMTAPI,
        account: EMTAccountClient,
        changes: dict,
        attribute: str,
        expected: object,
    ) -> None:
        """Position [0, 0], negative distances and text numbers are real cases."""
        api.reply(arrives(72), arrives_with(arrival(**changes)))

        [bus] = (await account.get_arrivals(72)).bus_arrivals

        assert getattr(bus, attribute) == expected

    @pytest.mark.parametrize(
        "defective",
        [
            arrival(line=None),
            arrival(estimateArrive="soon"),
            arrival(estimateArrive=[]),
            "text",
            None,
        ],
    )
    async def test_defective_bus_does_not_discard_the_others(
        self,
        api: FakeEMTAPI,
        account: EMTAccountClient,
        caplog: pytest.LogCaptureFixture,
        defective: object,
    ) -> None:
        api.reply(arrives(72), arrives_with(arrival(bus=1), defective, arrival(bus=2)))

        stop = await account.get_arrivals(72)

        assert [bus.bus_id for bus in stop.bus_arrivals] == [1, 2]
        assert "Ignoring a bus arrival" in caplog.text

    @pytest.mark.parametrize(
        "data",
        ["text", {"Arrive": []}, ["text"], [{"Other": 1}], [{"Arrive": {"line": "5"}}]],
        ids=["text", "object", "list-of-text", "no-arrive", "arrive-object"],
    )
    async def test_unknown_structure_is_not_a_stop_without_buses(
        self, api: FakeEMTAPI, account: EMTAccountClient, data: object
    ) -> None:
        api.reply(arrives(72), {"code": "00", "data": data})

        with pytest.raises(APIResponseError, match="Unexpected structure"):
            await account.get_arrivals(72)


class TestSingleStopClient:
    """EMTClient, the original interface, over the same requests."""

    async def test_whole_flow(self, api: FakeEMTAPI, session) -> None:
        api.reply(arrives(72), load("arrives_ok"))
        client = EMTClient("user@example.com", "password", 72, session, ["37"])

        assert [line.arrival for line in (await client.get_stop_info()).stop_lines] == [
            None
        ]
        stop = await client.get_arrivals()

        assert [line.arrival for line in stop.stop_lines] == [11]
        assert len(api.requests[LOGIN]) == 1
        assert len(api.requests[detail(72)]) == 1

    async def test_empty_credentials(self, session) -> None:
        with pytest.raises(InvalidCredentialsError):
            EMTClient("", "", 72, session)
