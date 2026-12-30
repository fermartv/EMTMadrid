"""Facts about the search of stops around a point."""

from typing import Any

import pytest

from emt_madrid import EMTAccountClient, Line, NearbyStop, Stop
from tests.contract.fake_emt_api import FakeEMTAPI, arroundxy, load

LATITUDE = 40.41678
LONGITUDE = -3.70379
SOL_300 = arroundxy("-3.703790", "40.416780", 300)


async def test_stops_come_with_their_distance_and_the_closest_first(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """The lines have no schedule, like in the search around a stop."""
    api.reply(SOL_300, load("arroundxy_ok"))

    nearby = await account.get_stops_near(latitude=LATITUDE, longitude=LONGITUDE)

    assert [(item.stop.stop_id, item.distance) for item in nearby] == [
        (2115, 239),
        (4025, 245),
    ]
    assert nearby[0] == NearbyStop(
        stop=Stop(
            stop_id=2115,
            stop_name="Plaza Santa Cruz-Plaza Mayor",
            stop_address="Plaza de Santa Cruz frente al Nº1",
            stop_coordinates=[-3.705616121396342, 40.41513710448409],
            stop_lines=[
                Line(
                    line_number="M3",
                    origin="PUERTA TOLEDO",
                    destination="PUERTA DEL SOL/SEVILLA",
                )
            ],
        ),
        distance=239,
    )


async def test_the_api_expects_the_longitude_first(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Swapped coordinates are not an error for the API: it finds no stops."""
    path = "/v2/transport/busemtmad/stops/arroundxy/-3.703790/40.416780/500/"
    api.reply(path, load("arroundxy_ok"))

    assert await account.get_stops_near(
        latitude=LATITUDE, longitude=LONGITUDE, radius=500
    )


async def test_coordinates_must_be_named(account: EMTAccountClient) -> None:
    with pytest.raises(TypeError):
        await account.get_stops_near(LATITUDE, LONGITUDE)  # type: ignore


async def test_tiny_coordinates_are_not_sent_in_scientific_notation(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(arroundxy("0.000010", "40.000000", 300), load("arroundxy_ok"))

    assert await account.get_stops_near(latitude=40, longitude=0.00001)


async def test_no_stops_nearby(api: FakeEMTAPI, account: EMTAccountClient) -> None:
    """The response has no "data" field."""
    api.reply(SOL_300, {"code": "01", "description": "NO data found"})

    assert await account.get_stops_near(latitude=LATITUDE, longitude=LONGITUDE) == []


@pytest.mark.parametrize(
    "defect", [{"stopId": None}, {"metersToPoint": None}], ids=["stop", "distance"]
)
async def test_defective_stop_does_not_discard_the_others(
    api: FakeEMTAPI, account: EMTAccountClient, defect: dict[str, Any]
) -> None:
    response = load("arroundxy_ok")
    response["data"][0] |= defect
    api.reply(SOL_300, response)

    nearby = await account.get_stops_near(latitude=LATITUDE, longitude=LONGITUDE)

    assert [item.stop.stop_id for item in nearby] == [4025]
