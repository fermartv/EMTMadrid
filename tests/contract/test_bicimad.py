"""Facts about the BiciMAD stations."""

import pytest

from emt_madrid import BikeStation, BikeStationNotFoundError, EMTAccountClient
from tests.contract.fake_emt_api import BICIMAD_STATIONS, FakeEMTAPI, load


@pytest.fixture(autouse=True)
def stations(api: FakeEMTAPI) -> None:
    api.reply(BICIMAD_STATIONS, load("bicimad_stations_ok"))


async def test_station_information(account: EMTAccountClient) -> None:
    """The id is internal; users know the number, which is also in the name.

    Bikes and free docks do not add up to the total in most stations, so the free
    docks are always the ones sent by the API.
    """
    station = await account.get_bike_station(5)

    assert station == BikeStation(
        station_id=1409,
        number="5",
        name="5 - Fuencarral",
        address="Calle Fuencarral nº 106",
        coordinates=[-3.7020842, 40.4285212],
        bikes=12,
        free_bases=14,
        total_bases=27,
        is_available=True,
    )


@pytest.mark.parametrize("number", ["25A", "25a", " 25A "])
async def test_numbers_can_have_letters(account: EMTAccountClient, number: str) -> None:
    assert (await account.get_bike_station(number)).station_id == 2


@pytest.mark.parametrize(
    ("no_available", "activate", "expected"),
    [(0, 1, True), (1, 1, False), (0, 0, False), ("1", 1, False)],
)
async def test_no_available_means_what_its_name_says(
    api: FakeEMTAPI,
    account: EMTAccountClient,
    no_available: object,
    activate: int,
    expected: bool,
) -> None:
    """The documentation states the opposite: "0.- Disable 1.- Enable".

    The 12 stations with a 1 had no bikes, no free docks and the light that means
    unavailable.
    """
    response = load("bicimad_stations_ok")
    response["data"][0] |= {"no_available": no_available, "activate": activate}
    api.reply(BICIMAD_STATIONS, response)

    assert (await account.get_bike_station("5")).is_available is expected


async def test_station_that_does_not_exist(account: EMTAccountClient) -> None:
    """The internal id does not work as a number."""
    with pytest.raises(BikeStationNotFoundError) as error:
        await account.get_bike_station(1409)

    assert error.value.number == "1409"


async def test_defective_station_does_not_discard_the_others(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    response = load("bicimad_stations_ok")
    response["data"].insert(0, {"id": "x"})
    api.reply(BICIMAD_STATIONS, response)

    assert len(await account.get_bike_stations()) == 2
