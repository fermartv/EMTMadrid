"""How each kind of failure reaches the user of the library."""

import asyncio
import inspect
from collections.abc import Awaitable, Callable

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import emt_madrid
from emt_madrid import (
    APILimitExceededError,
    APIResponseError,
    AuthenticationError,
    EMTAccountClient,
    EMTConnectionError,
    EMTError,
)
from emt_madrid.infrastructure.emt_api_config import EMTAPIConfig
from tests.contract.fake_emt_api import (
    BICIMAD_STATIONS,
    INCIDENTS,
    FakeEMTAPI,
    Reply,
    arrives,
    arroundstop,
    arroundxy,
    detail,
    load,
)

type Call = Callable[[EMTAccountClient], Awaitable[object]]

ENDPOINTS = [
    pytest.param(detail(72), lambda a: a.get_stop(72), id="detail"),
    pytest.param(arroundstop(72), lambda a: a.get_stop(72), id="arroundstop"),
    pytest.param(
        arroundxy("-3.703790", "40.416780", 300),
        lambda a: a.get_stops_near(latitude=40.41678, longitude=-3.70379),
        id="arroundxy",
    ),
    pytest.param(arrives(72), lambda a: a.get_arrivals(72), id="arrives"),
    pytest.param(INCIDENTS, lambda a: a.get_incidents(), id="incidents"),
    pytest.param(BICIMAD_STATIONS, lambda a: a.get_bike_stations(), id="bicimad"),
]


@pytest.fixture(autouse=True)
def stop_72(api: FakeEMTAPI) -> None:
    api.reply(detail(72), load("detail_ok"))


@pytest.mark.parametrize(("path", "call"), ENDPOINTS)
@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        pytest.param(load("limit_exceeded"), APILimitExceededError, id="code-98"),
        pytest.param(Reply("", 429), APILimitExceededError, id="http-429"),
        pytest.param(Reply("", 503), EMTConnectionError, id="http-503"),
        pytest.param(Reply("", 403), APIResponseError, id="http-403"),
        pytest.param({"code": "77"}, APIResponseError, id="unknown-code"),
        pytest.param({}, APIResponseError, id="empty-object"),
        pytest.param([], APIResponseError, id="not-an-object"),
        pytest.param("<html></html>", APIResponseError, id="not-json"),
        pytest.param("", APIResponseError, id="empty-body"),
        pytest.param(
            Reply(load("token_rejected"), 401), AuthenticationError, id="token"
        ),
    ],
)
async def test_every_endpoint_fails_the_same_way(
    api: FakeEMTAPI,
    account: EMTAccountClient,
    path: str,
    call: Call,
    reply: object,
    expected: type[EMTError],
) -> None:
    if path == arroundstop(72):
        api.reply(detail(72), load("detail_not_available"))
    api.reply(path, reply)

    with pytest.raises(expected) as error:
        await call(account)

    assert type(error.value).__module__ == EMTError.__module__


@pytest.mark.parametrize(("path", "call"), ENDPOINTS)
@pytest.mark.parametrize("data", ["text", {"key": "value"}], ids=["text", "object"])
async def test_every_endpoint_rejects_an_unknown_structure(
    api: FakeEMTAPI, account: EMTAccountClient, path: str, call: Call, data: object
) -> None:
    if path == arroundstop(72):
        api.reply(detail(72), load("detail_not_available"))
    api.reply(path, {"code": "00", "data": data})

    with pytest.raises(APIResponseError) as error:
        await call(account)

    assert type(error.value) is APIResponseError


async def test_code_80_without_the_usual_text_is_still_an_authentication_error(
    api: FakeEMTAPI, account: EMTAccountClient
) -> None:
    api.reply(INCIDENTS, {"code": "80"})

    with pytest.raises(AuthenticationError):
        await account.get_incidents()


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("texto de prueba", "Code: 77. texto de prueba"),
        ([{"ES": "texto"}, {"EN": "text"}], "Code: 77. texto / text"),
        (None, "Code: 77"),
    ],
    ids=["text", "by-language", "missing"],
)
async def test_errors_include_the_explanation_of_the_api(
    api: FakeEMTAPI, account: EMTAccountClient, description: object, expected: str
) -> None:
    api.reply(arrives(72), {"code": "77", "description": description})

    with pytest.raises(APIResponseError) as error:
        await account.get_arrivals(72)

    assert str(error.value).endswith(expected)


async def test_api_out_of_reach(
    monkeypatch: pytest.MonkeyPatch, unused_tcp_port: int
) -> None:
    async with aiohttp.ClientSession() as session:
        monkeypatch.setattr(
            EMTAPIConfig, "BASE_URL", f"http://127.0.0.1:{unused_tcp_port}/"
        )
        account = EMTAccountClient("user@example.com", "password", session)

        with pytest.raises(EMTConnectionError) as error:
            await account.get_stop(72)

    assert isinstance(error.value.__cause__, aiohttp.ClientError)


async def test_api_too_slow(monkeypatch: pytest.MonkeyPatch) -> None:
    """The library sets its own limit, whatever the one of the session."""

    async def never_answer(_: web.Request) -> web.Response:
        await asyncio.sleep(5)
        return web.Response()

    app = web.Application()
    app.router.add_get("/{path:.*}", never_answer)
    async with (
        TestServer(app) as server,
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None)) as session,
    ):
        monkeypatch.setattr(EMTAPIConfig, "BASE_URL", str(server.make_url("/")))
        monkeypatch.setattr(EMTAPIConfig, "TIMEOUT_SECONDS", 0.05)
        account = EMTAccountClient("user@example.com", "password", session)

        with pytest.raises(EMTConnectionError) as error:
            await account.validate_credentials()

    assert isinstance(error.value.__cause__, TimeoutError)


async def test_programming_errors_are_not_disguised(
    monkeypatch: pytest.MonkeyPatch, account: EMTAccountClient
) -> None:
    def broken(*_: object) -> None:
        raise KeyError("bug")

    monkeypatch.setattr(
        "emt_madrid.infrastructure.emt_api_repository.parse_stop_detail", broken
    )

    with pytest.raises(KeyError):
        await account.get_stop(72)


def test_every_exception_is_public_and_shares_the_base_class() -> None:
    from emt_madrid.domain import exceptions

    defined = {
        name
        for name, item in inspect.getmembers(exceptions, inspect.isclass)
        if item.__module__ == exceptions.__name__
    }

    assert defined <= set(emt_madrid.__all__)
    assert all(issubclass(getattr(emt_madrid, name), EMTError) for name in defined)
