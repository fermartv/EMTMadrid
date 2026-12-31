"""Local HTTP server that answers like the EMT API."""

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aiohttp import web

RESPONSES = Path(__file__).parent / "responses"

LOGIN = "/v1/mobilitylabs/user/login/"
INCIDENTS = "/v1/transport/busemtmad/lines/incidents/all/"
BICIMAD_STATIONS = "/v1/transport/bicimad/stations/"


def detail(stop_id: int) -> str:
    return f"/v1/transport/busemtmad/stops/{stop_id}/detail/"


def arrives(stop_id: int) -> str:
    return f"/v2/transport/busemtmad/stops/{stop_id}/arrives/"


def arroundstop(stop_id: int) -> str:
    return f"/v2/transport/busemtmad/stops/arroundstop/{stop_id}/0/"


def arroundxy(longitude: str, latitude: str, radius: int) -> str:
    return f"/v2/transport/busemtmad/stops/arroundxy/{longitude}/{latitude}/{radius}/"


def load(name: str) -> dict[str, Any]:
    """Return a new copy of a stored response."""
    return json.loads((RESPONSES / f"{name}.json").read_text(encoding="utf-8"))


def login_ok(token: str = "token-1") -> dict[str, Any]:
    return {
        "code": "00",
        "description": f"Register user: someone with token: {token}  Data recovered OK",
        "data": [{"accessToken": token, "tokenSecExpiration": 86399}],
    }


def arrival(**changes: Any) -> dict[str, Any]:
    """Return a bus as the arrivals endpoint sends it."""
    return {
        "line": "27",
        "stop": "72",
        "isHead": "False",
        "destination": "PLAZA CASTILLA",
        "deviation": 0,
        "bus": 532,
        "geometry": {"type": "Point", "coordinates": [-3.6929, 40.4186]},
        "estimateArrive": 125,
        "DistanceBus": 25,
        "positionTypeBus": "0",
    } | changes


def arrives_with(*arrivals: Any) -> dict[str, Any]:
    return {
        "code": "00",
        "description": "Data recovered OK",
        "data": [
            {
                "Arrive": list(arrivals),
                "StopInfo": [],
                "ExtraInfo": [],
                "Incident": {},
            }
        ],
    }


@dataclass
class Reply:
    body: Any
    status: int = 200


@dataclass
class Request:
    method: str
    headers: dict[str, str]
    body: Any


class FakeEMTAPI:
    """Answers each path with its replies, repeating the last one."""

    def __init__(self) -> None:
        self._replies: dict[str, list[Reply]] = {}
        self.requests: dict[str, list[Request]] = defaultdict(list)
        self.reply(LOGIN, login_ok())

    def reply(self, path: str, *replies: Any) -> None:
        self._replies[path] = [
            reply if isinstance(reply, Reply) else Reply(reply) for reply in replies
        ]

    async def handle(self, request: web.Request) -> web.Response:
        text = await request.text()
        self.requests[request.path].append(
            Request(
                request.method,
                dict(request.headers),
                json.loads(text) if text else None,
            )
        )
        replies = self._replies.get(request.path)
        if replies is None:
            return web.Response(status=404, text="Not found")
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(reply.body, str):
            return web.Response(status=reply.status, text=reply.body)
        return web.json_response(reply.body, status=reply.status)
