"""Wrapper for the Madrid EMT (Empresa Municipal de Trasnportes) API."""

from .domain.bus_arrival import BusArrival
from .domain.exceptions import (
    ArrivalsNotFoundError,
    AuthenticationError,
    EMTConnectionError,
    StopNotFoundError,
)
from .domain.line import Line
from .domain.stop import Stop
from .main import EMTClient

__all__ = [
    "ArrivalsNotFoundError",
    "AuthenticationError",
    "BusArrival",
    "EMTClient",
    "EMTConnectionError",
    "Line",
    "Stop",
    "StopNotFoundError",
]
