"""Facts about the service alerts."""

from datetime import UTC, datetime

import pytest

from emt_madrid import APIResponseError, EMTAccountClient, IncidentStatus
from emt_madrid.infrastructure.parsing import MADRID
from tests.contract.fake_emt_api import INCIDENTS, FakeEMTAPI, load


@pytest.fixture(autouse=True)
def on_december_30(monkeypatch: pytest.MonkeyPatch, api: FakeEMTAPI) -> None:
    monkeypatch.setattr(
        "emt_madrid.account._now",
        lambda: datetime(2026, 12, 30, 12, 0, tzinfo=MADRID),
    )
    api.reply(INCIDENTS, load("incidents_ok"))


async def test_incident_information(account: EMTAccountClient) -> None:
    """Descriptions are HTML, and causes and effects have a numeric prefix."""
    [incident] = await account.get_incidents()

    assert incident.incident_id == "ACTIVE-LIST"
    assert incident.title == "Obras: Doctor Esquerdo, afectadas 6 líneas de EMT."
    assert incident.description == (
        "La parada 151 se traslada 30 metros.\nVer más detalle\nen el documento."
    )
    assert incident.cause == "Obras"
    assert incident.effect == "Parada trasladada"
    assert incident.url == "http://feeds.emtmadrid.es:8082/docs/parada-151.pdf"


async def test_dates_are_in_madrid_time(account: EMTAccountClient) -> None:
    """They have no time zone, and the hour has a single digit before 10."""
    [incident] = await account.get_incidents()

    assert incident.start == datetime(2026, 9, 17, 6, 0, tzinfo=UTC)
    assert incident.end == datetime(2027, 9, 14, 14, 28, tzinfo=UTC)


async def test_affected_lines_can_be_a_list_a_text_or_missing(
    account: EMTAccountClient,
) -> None:
    incidents = await account.get_incidents(status=None)

    assert [incident.lines for incident in incidents] == [
        ["2", "143", "145"],
        ["1"],
        ["001", "Info. Diurno"],
        [],
    ]


async def test_the_feed_mixes_active_upcoming_and_finished_alerts(
    account: EMTAccountClient,
) -> None:
    """Some of them end before they start, so their validity is unknown."""
    by_status = {
        status: [i.incident_id for i in await account.get_incidents(status=status)]
        for status in IncidentStatus
    }

    assert by_status == {
        IncidentStatus.ACTIVE: ["ACTIVE-LIST"],
        IncidentStatus.UPCOMING: ["UPCOMING-TEXT"],
        IncidentStatus.FINISHED: ["FINISHED-INTERNAL-CODE"],
        IncidentStatus.UNKNOWN: ["NO-LINES-WRONG-DATES"],
    }


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("1", ["UPCOMING-TEXT"]),
        ("001", ["FINISHED-INTERNAL-CODE"]),
        ("143", ["ACTIVE-LIST"]),
        ("14", []),
    ],
)
async def test_lines_are_compared_as_exact_text(
    account: EMTAccountClient, line: str, expected: list[str]
) -> None:
    """The API itself mixes 1 and 001 when it is asked for a single line."""
    incidents = await account.get_incidents([line], status=None)

    assert [incident.incident_id for incident in incidents] == expected


@pytest.mark.parametrize(
    "defective", [None, {}, {"guid": "X"}, {"title": "Without identifier"}]
)
async def test_defective_alert_does_not_discard_the_others(
    api: FakeEMTAPI, account: EMTAccountClient, defective: object
) -> None:
    response = load("incidents_ok")
    response["data"][0]["item"].insert(1, defective)
    api.reply(INCIDENTS, response)

    assert len(await account.get_incidents(status=None)) == 4


@pytest.mark.parametrize("channel", [{}, {"item": None}, {"item": []}])
async def test_no_alerts(
    api: FakeEMTAPI, account: EMTAccountClient, channel: dict
) -> None:
    """Never observed. An RSS channel without alerts may have no "item"."""
    api.reply(INCIDENTS, {"code": "00", "data": [channel]})

    assert await account.get_incidents(status=None) == []


@pytest.mark.parametrize("data", [["text"], [{"item": "text"}]])
async def test_unknown_structure_is_not_a_network_without_alerts(
    api: FakeEMTAPI, account: EMTAccountClient, data: list
) -> None:
    api.reply(INCIDENTS, {"code": "00", "data": data})

    with pytest.raises(APIResponseError, match="Unexpected structure"):
        await account.get_incidents(status=None)


async def test_unreadable_dates(api: FakeEMTAPI, account: EMTAccountClient) -> None:
    response = load("incidents_ok")
    response["data"][0]["item"] = [
        {"guid": "1", "title": "Title", "rssAfectaDesde": "soon"}
    ]
    api.reply(INCIDENTS, response)

    [incident] = await account.get_incidents(status=IncidentStatus.UNKNOWN)

    assert incident.start is None
    assert incident.end is None


@pytest.mark.parametrize(
    ("effect", "expected"),
    [
        ("09 - Parada trasladada", "Parada trasladada"),
        ("05.01 - Desvío programado (L-V)", "Desvío programado (L-V)"),
        ("Desvío - Sol", "Desvío - Sol"),
        ("Otros efectos", "Otros efectos"),
        ("", None),
    ],
)
async def test_effect_without_its_code(
    account: EMTAccountClient, api: FakeEMTAPI, effect: str, expected: str | None
) -> None:
    """Some codes have a subcode, and a text with a dash is not a code."""
    response = load("incidents_ok")
    response["data"][0]["item"][0]["GoogleTransitEffect"] = effect
    api.reply(INCIDENTS, response)

    [incident] = await account.get_incidents()
    assert incident.effect == expected
