from collections.abc import AsyncIterator

import aiohttp
import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import TestServer

from emt_madrid import EMTAccountClient
from emt_madrid.infrastructure.emt_api_config import EMTAPIConfig
from tests.contract.fake_emt_api import FakeEMTAPI


@pytest_asyncio.fixture
async def api(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FakeEMTAPI]:
    fake = FakeEMTAPI()
    app = web.Application()
    app.router.add_route("*", "/{path:.*}", fake.handle)
    async with TestServer(app) as server:
        monkeypatch.setattr(EMTAPIConfig, "BASE_URL", str(server.make_url("/")))
        yield fake


@pytest_asyncio.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client_session:
        yield client_session


@pytest_asyncio.fixture
async def account(api: FakeEMTAPI, session: aiohttp.ClientSession) -> EMTAccountClient:
    return EMTAccountClient("user@example.com", "secret-password", session)
