"""Wrapper for the Madrid EMT (Empresa Municipal de Transportes) API."""

from .account import EMTAccountClient
from .domain.bike_station import BikeStation
from .domain.bus_arrival import BusArrival
from .domain.day_type import DayType
from .domain.exceptions import (
    APILimitExceededError,
    APIResponseError,
    AuthenticationError,
    BikeStationNotFoundError,
    EMTConnectionError,
    EMTError,
    InvalidCredentialsError,
    InvalidTokenError,
    LinesNotFoundError,
    StopNotFoundError,
)
from .domain.incident import Incident, IncidentStatus
from .domain.line import Line
from .domain.nearby_stop import NearbyStop
from .domain.stop import Stop
from .main import EMTClient

__all__ = [
    "APILimitExceededError",
    "APIResponseError",
    "AuthenticationError",
    "BikeStation",
    "BikeStationNotFoundError",
    "BusArrival",
    "DayType",
    "EMTAccountClient",
    "EMTClient",
    "EMTConnectionError",
    "EMTError",
    "Incident",
    "IncidentStatus",
    "InvalidCredentialsError",
    "InvalidTokenError",
    "Line",
    "LinesNotFoundError",
    "NearbyStop",
    "Stop",
    "StopNotFoundError",
]
