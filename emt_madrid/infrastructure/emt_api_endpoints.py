"""Endpoints for the EMT API."""

from typing import ClassVar, TypedDict


class EndpointBase(TypedDict):
    description: str
    endpoint: str
    method: str
    headers: dict[str, str]
    responses: dict[str, str]


class EndpointWithoutData(EndpointBase):
    data: None


class EndpointWithData(EndpointBase):
    data: dict[str, str]


class Auth:
    LOGIN: ClassVar[EndpointWithoutData] = {
        "description": "Endpoint to authenticate and get an access token.",
        "endpoint": "v1/mobilitylabs/user/login/",
        "method": "GET",
        "headers": {"email": "", "password": ""},
        "data": None,
        "responses": {
            "token_extended": "01",
            "token_registered": "00",
            "invalid_password": "89",
            "user_does_not_exist": "92",
            "api_limit_exceeded": "98",
        },
    }


class Stops:
    DETAIL: ClassVar[EndpointWithoutData] = {
        "description": "Most complete endpoint to get information about a bus stop.",
        "endpoint": "v1/transport/busemtmad/stops/{stop_id}/detail/",
        "method": "GET",
        "headers": {"accessToken": ""},
        "data": None,
        "responses": {
            "stop_data_retrieved": "00",
            "detail_not_available": "81",
            "stop_not_found": "90",
            "invalid_token": "80",
            "api_limit_exceeded": "98",
        },
    }

    ARROUNDSTOP: ClassVar[EndpointWithoutData] = {
        "description": "Get information about stops around a specific stop.",
        "endpoint": "v2/transport/busemtmad/stops/arroundstop/{stop_id}/0/",
        "method": "GET",
        "headers": {"accessToken": ""},
        "data": None,
        "responses": {
            "stop_data_retrieved": "00",
            "stop_not_found": "01",
            "invalid_token": "80",
            "api_limit_exceeded": "98",
        },
    }

    ARROUNDXY: ClassVar[EndpointWithoutData] = {
        "description": "Get the stops around a point, the closest first.",
        "endpoint": (
            "v2/transport/busemtmad/stops/arroundxy/"
            "{longitude:.6f}/{latitude:.6f}/{radius:.0f}/"
        ),
        "method": "GET",
        "headers": {"accessToken": ""},
        "data": None,
        "responses": {
            "stops_retrieved": "00",
            "no_stops_nearby": "01",
            "invalid_token": "80",
            "api_limit_exceeded": "98",
        },
    }

    ARRIVAL: ClassVar[EndpointWithData] = {
        "description": "Get information about arrivals at a specific stop.",
        "endpoint": "v2/transport/busemtmad/stops/{stop_id}/arrives/",
        "method": "POST",
        "headers": {"accessToken": ""},
        "data": {"stopId": "", "Text_EstimationsRequired_YN": "Y"},
        "responses": {
            "arrivals_retrieved": "00",
            "no_estimations": "01",
            "stop_not_found": "80",
            "api_limit_exceeded": "98",
        },
    }


class Lines:
    INCIDENTS: ClassVar[EndpointWithoutData] = {
        "description": (
            "Get the service alerts of every line. Asking for a single line is "
            "unreliable: it mixes and misses alerts. 'all' must be in lower case."
        ),
        "endpoint": "v1/transport/busemtmad/lines/incidents/all/",
        "method": "GET",
        "headers": {"accessToken": ""},
        "data": None,
        "responses": {
            "incidents_retrieved": "00",
            "invalid_token": "80",
            "api_limit_exceeded": "98",
        },
    }


class BiciMAD:
    STATIONS: ClassVar[EndpointWithoutData] = {
        "description": "Get every BiciMAD station with its occupancy.",
        "endpoint": "v1/transport/bicimad/stations/",
        "method": "GET",
        "headers": {"accessToken": ""},
        "data": None,
        "responses": {
            "stations_retrieved": "00",
            "invalid_token": "80",
            "api_limit_exceeded": "98",
        },
    }
