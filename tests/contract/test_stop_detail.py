"""Facts about the information of a stop."""

from datetime import datetime, time

import pytest

from emt_madrid import (
    APIResponseError,
    DayType,
    EMTAccountClient,
    Line,
    LinesNotFoundError,
    StopNotFoundError,
)
from emt_madrid.infrastructure.parsing import MADRID
from tests.contract.fake_emt_api import (
    FakeEMTAPI,
    arrival,
    arrives,
    arrives_with,
    arroundstop,
    detail,
    load,
)


def _lines_by_number(lines: list[Line]) -> dict[str, Line]:
    return {line.line_number: line for line in lines}


def _detail_with_line(**changes: object) -> dict:
    response = load("detail_ok")
    stop = response["data"][0]["stops"][0]
    stop["dataLine"] = [stop["dataLine"][0] | changes]
    return response


async def test_stop_information(api: FakeEMTAPI, account: EMTAccountClient) -> None:
    """Frequencies arrive as text and the public code of a line is its label."""
    api.reply(detail(72), load("detail_ok"))

    stop = await account.get_stop(72)

    assert stop.stop_id == 72
    assert stop.stop_name == "Cibeles-Casa de América"
    assert stop.stop_address == "Pº de Recoletos, 2 (Pza. de Cibeles)"
    assert stop.stop_coordinates == [-3.69214452424823, 40.4203613685499]
    assert _lines_by_number(stop.stop_lines)["C03"] == Line(
        line_number="C03",
        origin="PUERTA TOLEDO",
        destination="ARGÜELLES",
        min_frequency=10,
        max_frequency=20,
        start_time=time(7, 0),
        end_time=time(23, 0),
        day_type=DayType.WORKING_DAY,
    )


async def test_destination_of_a_line_is_the_one_shown_by_its_buses(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Direction "A" means heading to header A, and "B" to header B.

    Both responses were captured from the same stop within a few days. Line 37 is
    the only one in direction "A" that has buses.
    """
    api.reply(detail(72), load("detail_ok"))
    api.reply(arrives(72), load("arrives_ok"))

    stop = await account.get_arrivals(72)

    lines = _lines_by_number(stop.stop_lines)
    assert stop.bus_arrivals
    for bus in stop.bus_arrivals:
        assert lines[bus.line].destination == bus.destination
    assert lines["37"].origin == "PUENTE VALLECAS"
    assert lines["37"].destination == "CUATRO CAMINOS"


@pytest.mark.parametrize("direction", [None, "", "X"])
async def test_unknown_direction_is_read_as_b(
    api: FakeEMTAPI, account: EMTAccountClient, direction: str | None
) -> None:
    """Never observed. The line is still useful, so it is kept."""
    api.reply(detail(72), _detail_with_line(direction=direction))

    [line] = (await account.get_stop(72)).stop_lines

    assert (line.origin, line.destination) == ("SOL/SEVILLA", "CHAMARTIN")


async def test_night_lines_end_before_they_start(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """The service of N1 goes from 23:40 to 05:45 of the next day."""
    api.reply(detail(72), _detail_with_line(startTime="23:40", stopTime="05:45"))

    [line] = (await account.get_stop(72)).stop_lines

    assert (line.start_time, line.end_time) == (time(23, 40), time(5, 45))


@pytest.mark.parametrize(
    ("field", "value", "attribute"),
    [
        ("startTime", "24:30", "start_time"),
        ("stopTime", None, "end_time"),
        ("maxFreq", "", "max_frequency"),
        ("minFreq", None, "min_frequency"),
        ("dayType", "VI", "day_type"),
    ],
)
async def test_unreadable_schedule_does_not_discard_the_line(
    api: FakeEMTAPI,
    account: EMTAccountClient,
    field: str,
    value: str | None,
    attribute: str,
) -> None:
    api.reply(detail(72), _detail_with_line(**{field: value}))

    [line] = (await account.get_stop(72)).stop_lines

    assert line.line_number == "5"
    assert getattr(line, attribute) is None


async def test_line_without_public_code_is_skipped(
    api: FakeEMTAPI, account: EMTAccountClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = load("detail_ok")
    lines = response["data"][0]["stops"][0]["dataLine"]
    total = len(lines)
    del lines[0]["label"]
    api.reply(detail(72), response)

    stop = await account.get_stop(72)

    assert len(stop.stop_lines) == total - 1
    assert "Ignoring a line" in caplog.text


async def test_missing_location(api: FakeEMTAPI, account: EMTAccountClient) -> None:
    response = load("detail_ok")
    response["data"][0]["stops"][0]["geometry"] = None
    api.reply(detail(72), response)

    assert (await account.get_stop(72)).stop_coordinates == []


async def test_stop_that_does_not_exist(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Code 90, with a description that says nothing about the stop."""
    api.reply(detail(99999), load("detail_stop_not_found"))

    with pytest.raises(StopNotFoundError) as error:
        await account.get_stop(99999)

    assert error.value.stop_id == 99999


@pytest.mark.parametrize("data", [None, [], [{}], [{"stops": []}], "text"])
async def test_success_without_stop(
    api: FakeEMTAPI, account: EMTAccountClient, data: object
) -> None:
    api.reply(detail(72), {"code": "00", "data": data})

    with pytest.raises(APIResponseError):
        await account.get_stop(72)


class TestStopWithoutDetail:
    """Code 81: a line of the stop has no schedule for the current type of day.

    The API then refuses to give the detail of the whole stop. The search of nearby
    stops with radius 0 returns the same stop, without schedules.
    """

    async def test_information_comes_from_the_nearby_stops(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        """The address is padded with spaces."""
        api.reply(detail(4490), load("detail_not_available"))
        api.reply(arroundstop(4490), load("arroundstop_ok"))

        stop = await account.get_stop(4490)

        assert stop.stop_id == 4490
        assert stop.stop_name == "Camino de Santiago-Valcarlos"
        assert stop.stop_address == "Valcarlos con Av. Camino de Santiago"
        assert stop.stop_lines == [
            Line(line_number="172", origin="TELEFONICA", destination="LAS TABLAS"),
            Line(line_number="172SF", origin="TELEFONICA", destination="LAS TABLAS"),
        ]

    async def test_lines_use_the_public_code_like_the_arrivals(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        """Here "line" is an internal code: 077 for the 77 and 505 for the N5."""
        nearby = load("arroundstop_ok")
        nearby["data"][0]["stopId"] = 2951
        base = nearby["data"][0]["lines"][0]
        nearby["data"][0]["lines"] = [
            base | {"line": "077", "label": "77"},
            base | {"line": "505", "label": "N5"},
        ]
        api.reply(detail(2951), load("detail_not_available"))
        api.reply(arroundstop(2951), nearby)
        api.reply(
            arrives(2951),
            arrives_with(
                arrival(line="77", estimateArrive=180),
                arrival(line="N5", estimateArrive=300),
            ),
        )

        stop = await account.get_arrivals(2951, ["77", "N5"])

        assert {line.line_number: line.arrival for line in stop.stop_lines} == {
            "77": 3,
            "N5": 5,
        }

    async def test_a_terminus_has_the_same_line_in_both_directions(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        """Seen in stop 4514 with line 1. Circular lines have a blank header B."""
        nearby = load("arroundstop_ok")
        line_1 = {"line": "001", "label": "1", "nameA": "CRISTO REY"}
        nearby["data"][0]["lines"] = [
            line_1 | {"nameB": "PROSPERIDAD", "to": "B"},
            line_1 | {"nameB": "PROSPERIDAD", "to": "A"},
            {
                "line": "069",
                "label": "C2",
                "nameA": "CIRCULAR 2",
                "nameB": " ",
                "to": "B",
            },
        ]
        api.reply(detail(4490), load("detail_not_available"))
        api.reply(arroundstop(4490), nearby)

        stop = await account.get_stop(4490)

        assert [
            (line.line_number, line.origin, line.destination)
            for line in stop.stop_lines
        ] == [
            ("1", "CRISTO REY", "PROSPERIDAD"),
            ("1", "PROSPERIDAD", "CRISTO REY"),
            ("C2", "CIRCULAR 2", ""),
        ]

    @pytest.mark.parametrize(
        "nearby",
        [
            {"code": "01", "description": "Error managing internal services"},
            {"code": "00", "data": []},
        ],
        ids=["code-01", "no-stops"],
    )
    async def test_stop_that_does_not_exist(
        self, api: FakeEMTAPI, account: EMTAccountClient, nearby: dict
    ) -> None:
        api.reply(detail(4490), load("detail_not_available"))
        api.reply(arroundstop(4490), nearby)

        with pytest.raises(StopNotFoundError) as error:
            await account.get_stop(4490)

        assert error.value.stop_id == 4490


class TestLineSelection:
    async def test_only_the_requested_lines(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        api.reply(detail(72), load("detail_ok"))

        stop = await account.get_stop(72, ["37", "27"])

        assert [line.line_number for line in stop.stop_lines] == ["27", "37"]

    async def test_error_names_the_lines_that_do_not_serve_the_stop(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        api.reply(detail(72), load("detail_ok"))

        with pytest.raises(LinesNotFoundError) as error:
            await account.get_stop(72, ["27", "999", "037"])

        assert error.value.lines == ["037", "999"]


class TestStopCache:
    """Schedules depend on the type of day, so the information lasts one day."""

    @pytest.fixture
    def clock(self, monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
        now = [datetime(2027, 1, 1, 23, 59, tzinfo=MADRID)]
        monkeypatch.setattr("emt_madrid.account._now", lambda: now[0])
        return now

    async def test_is_requested_again_when_the_day_changes_in_madrid(
        self, api: FakeEMTAPI, account: EMTAccountClient, clock: list[datetime]
    ) -> None:
        api.reply(detail(72), load("detail_ok"))
        api.reply(arrives(72), load("arrives_ok"))

        await account.get_arrivals(72)
        await account.get_arrivals(72)
        assert len(api.requests[detail(72)]) == 1

        clock[0] = datetime(2027, 1, 2, 0, 1, tzinfo=MADRID)
        await account.get_arrivals(72)
        assert len(api.requests[detail(72)]) == 2

    async def test_can_be_refreshed_on_demand(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        api.reply(detail(72), load("detail_ok"))

        await account.get_stop(72)
        await account.get_stop(72, refresh=True)

        assert len(api.requests[detail(72)]) == 2

    async def test_results_are_independent(
        self, api: FakeEMTAPI, account: EMTAccountClient
    ) -> None:
        api.reply(detail(72), load("detail_ok"))
        api.reply(arrives(72), load("arrives_ok"))

        first = await account.get_arrivals(72)
        first.stop_lines.clear()
        first.stop_coordinates.clear()
        first.bus_arrivals.clear()
        second = await account.get_arrivals(72)

        assert second.stop_lines[0].destination == "CHAMARTIN"
        assert second.stop_coordinates
        assert second.bus_arrivals
        assert all(
            line.arrival is None for line in (await account.get_stop(72)).stop_lines
        )
