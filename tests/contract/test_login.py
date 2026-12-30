"""Facts about the login endpoint and the access token."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from emt_madrid import (
    APILimitExceededError,
    APIResponseError,
    AuthenticationError,
    EMTAccountClient,
    EMTConnectionError,
    InvalidCredentialsError,
)
from tests.contract.fake_emt_api import (
    BICIMAD_STATIONS,
    LOGIN,
    FakeEMTAPI,
    Reply,
    arrives,
    detail,
    load,
    login_ok,
)


def _login_extended(expires_at: datetime) -> dict:
    return {
        "code": "01",
        "description": "Token extend  into control-cache Data recovered OK",
        "data": [
            {
                "accessToken": "token-1",
                "tokenSecExpiration": 86399,
                "tokenDteExpiration": {"$date": int(expires_at.timestamp() * 1000)},
            }
        ],
    }


async def test_credentials_travel_in_the_headers(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    await account.validate_credentials()

    [request] = api.requests[LOGIN]
    assert request.method == "GET"
    assert request.headers["email"] == "user@example.com"
    assert request.headers["password"] == "secret-password"


async def test_code_00_is_a_new_token_and_01_an_extended_one(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """Both are successful logins, and each one tells the expiration its own way."""
    api.reply(
        LOGIN, login_ok(), _login_extended(datetime.now(UTC) + timedelta(hours=1))
    )
    api.reply(BICIMAD_STATIONS, load("bicimad_stations_ok"))

    await account.validate_credentials()
    await account.validate_credentials()
    await account.get_bike_stations()

    [request] = api.requests[BICIMAD_STATIONS]
    assert request.headers["accessToken"] == "token-1"
    assert len(api.requests[LOGIN]) == 2


async def test_expired_token_is_renewed_before_the_next_request(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(
        LOGIN,
        _login_extended(datetime.now(UTC) - timedelta(seconds=1)),
        login_ok("token-2"),
    )
    api.reply(BICIMAD_STATIONS, load("bicimad_stations_ok"))

    await account.validate_credentials()
    await account.get_bike_stations()

    [request] = api.requests[BICIMAD_STATIONS]
    assert request.headers["accessToken"] == "token-2"


@pytest.mark.parametrize("response", ["login_invalid_password", "login_user_not_found"])
async def test_wrong_credentials(
    api: FakeEMTAPI, account: EMTAccountClient, response: str
) -> None:
    """Code 89 is a wrong password and 92 an unknown user. Both use HTTP 200."""
    api.reply(LOGIN, load(response))

    with pytest.raises(InvalidCredentialsError):
        await account.validate_credentials()


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (load("limit_exceeded"), APILimitExceededError),
        (Reply("Service Unavailable", 503), EMTConnectionError),
        ({"code": "77", "description": "Something new"}, APIResponseError),
        ({"code": "00", "data": []}, APIResponseError),
        ({"code": "00", "data": [{"accessToken": None}]}, APIResponseError),
    ],
    ids=["limit", "http-503", "unknown-code", "no-data", "no-token"],
)
async def test_other_login_failures_are_not_reported_as_wrong_credentials(
    api: FakeEMTAPI,
    account: EMTAccountClient,
    reply: dict | Reply,
    expected: type[Exception],
) -> None:
    """Otherwise the user would be asked for a password that is right."""
    api.reply(LOGIN, reply)

    with pytest.raises(expected) as error:
        await account.validate_credentials()

    assert not isinstance(error.value, AuthenticationError)


async def test_http_401_at_login_is_an_authentication_error(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(LOGIN, Reply({"code": "80"}, 401))

    with pytest.raises(AuthenticationError):
        await account.validate_credentials()


async def test_errors_never_contain_secrets(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    """The API includes the token and the user in some descriptions."""
    token = "12345678-abcd-1234-abcd-1234567890ab"
    api.reply(
        LOGIN,
        {"code": "77", "description": f"user@example.com with token: {token} failed"},
    )

    with pytest.raises(APIResponseError) as error:
        await account.validate_credentials()

    assert str(error.value).endswith("Code: 77. *** with token: *** failed")


@pytest.mark.parametrize(
    "rejection",
    [Reply(load("token_rejected"), 401), Reply(load("token_rejected"), 200)],
    ids=["http-401", "http-200"],
)
async def test_token_rejected_before_its_expiration_is_renewed_once(
    api: FakeEMTAPI, account: EMTAccountClient, rejection: Reply
) -> None:
    """Some endpoints reject the token with HTTP 401 and others with HTTP 200."""
    api.reply(LOGIN, login_ok("token-1"), login_ok("token-2"))
    api.reply(BICIMAD_STATIONS, rejection, load("bicimad_stations_ok"))

    stations = await account.get_bike_stations()

    assert stations
    assert [r.headers["accessToken"] for r in api.requests[BICIMAD_STATIONS]] == [
        "token-1",
        "token-2",
    ]


@pytest.mark.parametrize(
    "expiration",
    [
        {"tokenDteExpiration": {"$date": 10**18}},
        {"tokenDteExpiration": {"$date": 10**400}},
        {"tokenSecExpiration": 10**15},
    ],
    ids=["date", "huge-date", "seconds"],
)
async def test_impossible_expiration_is_ignored(
    api: FakeEMTAPI, account: EMTAccountClient, expiration: dict
) -> None:
    """The token is used until the API rejects it."""
    api.reply(LOGIN, {"code": "00", "data": [{"accessToken": "token-1", **expiration}]})
    api.reply(BICIMAD_STATIONS, load("bicimad_stations_ok"))

    assert await account.get_bike_stations()
    assert await account.get_bike_stations()
    assert len(api.requests[LOGIN]) == 1


async def test_token_rejected_twice_does_not_loop(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(BICIMAD_STATIONS, Reply(load("token_rejected"), 401))

    with pytest.raises(AuthenticationError) as error:
        await account.get_bike_stations()

    assert not isinstance(error.value, InvalidCredentialsError)
    assert len(api.requests[LOGIN]) == 2
    assert len(api.requests[BICIMAD_STATIONS]) == 2


async def test_simultaneous_requests_share_one_login(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    for stop_id in (72, 73, 74):
        api.reply(detail(stop_id), load("detail_ok"))
        api.reply(arrives(stop_id), load("arrives_ok"))

    await asyncio.gather(*(account.get_arrivals(stop_id) for stop_id in (72, 73, 74)))

    assert len(api.requests[LOGIN]) == 1


async def test_simultaneous_requests_with_a_rejected_token_share_one_login(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(LOGIN, login_ok("token-1"), login_ok("token-2"))
    rejected = Reply(load("token_rejected"), 401)
    api.reply(
        BICIMAD_STATIONS, rejected, rejected, rejected, load("bicimad_stations_ok")
    )
    await account.validate_credentials()

    await asyncio.gather(*(account.get_bike_stations() for _ in range(3)))

    assert len(api.requests[LOGIN]) == 2


async def test_failed_login_reaches_every_waiting_request_and_can_be_retried(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(LOGIN, Reply("Service Unavailable", 503), login_ok())
    api.reply(BICIMAD_STATIONS, load("bicimad_stations_ok"))

    errors = await asyncio.gather(
        *(account.get_bike_stations() for _ in range(3)), return_exceptions=True
    )

    assert [type(error) for error in errors] == [EMTConnectionError] * 3
    assert len(api.requests[LOGIN]) == 1
    assert await account.get_bike_stations()


async def test_cancelling_a_request_does_not_cancel_the_shared_login(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(BICIMAD_STATIONS, load("bicimad_stations_ok"))
    impatient = asyncio.create_task(account.get_bike_stations())
    patient = asyncio.create_task(account.get_bike_stations())
    await asyncio.sleep(0)

    impatient.cancel()

    assert await patient
    assert len(api.requests[LOGIN]) == 1
