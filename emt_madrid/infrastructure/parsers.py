"""Conversion of EMT API data into domain models.

A defective item never discards the rest: it is skipped with a warning. When the list
that should contain the items is not recognizable, the whole response is an error, so
that it is not mistaken for an empty one.
"""

import logging
import re
from collections.abc import Callable
from typing import Any

from emt_madrid.domain.bike_station import BikeStation
from emt_madrid.domain.bus_arrival import BusArrival
from emt_madrid.domain.day_type import DayType
from emt_madrid.domain.exceptions import APIResponseError
from emt_madrid.domain.incident import Incident
from emt_madrid.domain.line import Line
from emt_madrid.domain.nearby_stop import NearbyStop
from emt_madrid.domain.stop import Stop
from emt_madrid.infrastructure.parsing import (
    first_dict,
    html_to_text,
    to_coordinates,
    to_int,
    to_list,
    to_madrid_datetime,
    to_text,
    to_time,
)

_LOGGER = logging.getLogger(__name__)

_CODE = re.compile(r"^\s*\d+(\.\d+)*\s+-\s+")

_DAY_TYPES = {
    "LA": DayType.WORKING_DAY,
    "SA": DayType.SATURDAY,
    "FE": DayType.FESTIVE,
}


def _read_list(container: dict[str, Any], key: str, subject: str) -> list[Any]:
    """Return a list of the response, which is empty if it is missing or null."""
    value = container.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        raise APIResponseError(
            f'Unexpected structure in {subject}: "{key}" is not a list '
            f"but {type(value).__name__}"
        )
    return value


def _read_container(response: dict[str, Any], subject: str) -> dict[str, Any] | None:
    """Return the object that wraps the items in "data", or None if it is empty."""
    data = _read_list(response, "data", subject)
    if not data:
        return None
    if not isinstance(data[0], dict):
        raise APIResponseError(
            f'Unexpected structure in {subject}: "data" does not contain an object '
            f"but {type(data[0]).__name__}"
        )
    return data[0]


def _parse_items[T](
    items: Any, parse: Callable[[dict[str, Any]], T | None], description: str
) -> list[T]:
    result = []
    for item in to_list(items):
        parsed = parse(item) if isinstance(item, dict) else None
        if parsed is None:
            _LOGGER.warning("Ignoring a %s with unexpected data: %s", description, item)
        else:
            result.append(parsed)
    return result


def _origin_and_destination(
    direction: Any, header_a: Any, header_b: Any
) -> tuple[str, str]:
    """Return the termini in travel order.

    The API names the direction after the terminus the bus is heading to: "B"
    means from A to B and "A" from B to A. Any other value is read as "B".
    """
    if to_text(direction).upper() == "A":
        return to_text(header_b), to_text(header_a)
    return to_text(header_a), to_text(header_b)


def _parse_detail_line(data: dict[str, Any]) -> Line | None:
    line_number = to_text(data.get("label"))
    if not line_number:
        return None
    origin, destination = _origin_and_destination(
        data.get("direction"), data.get("headerA"), data.get("headerB")
    )
    return Line(
        line_number=line_number,
        origin=origin,
        destination=destination,
        max_frequency=to_int(data.get("maxFreq")),
        min_frequency=to_int(data.get("minFreq")),
        start_time=to_time(data.get("startTime")),
        end_time=to_time(data.get("stopTime")),
        day_type=_DAY_TYPES.get(to_text(data.get("dayType"))),
    )


def _parse_nearby_line(data: dict[str, Any]) -> Line | None:
    # "line" is an internal code ("077", "505"); "label" is the public one ("77",
    # "N5"), the only one that matches the arrivals.
    line_number = to_text(data.get("label"))
    if not line_number:
        return None
    origin, destination = _origin_and_destination(
        data.get("to"), data.get("nameA"), data.get("nameB")
    )
    return Line(line_number=line_number, origin=origin, destination=destination)


def parse_stop_detail(stop_id: int, response: dict[str, Any]) -> Stop | None:
    """Return the stop of a DETAIL response, or None if there is none."""
    data = first_dict(first_dict(response.get("data")).get("stops"))
    if not data:
        return None
    return Stop(
        stop_id=stop_id,
        stop_name=to_text(data.get("name")) or "Unknown",
        stop_address=to_text(data.get("postalAddress")) or "Unknown",
        stop_coordinates=to_coordinates(data.get("geometry")),
        stop_lines=_parse_items(data.get("dataLine"), _parse_detail_line, "line"),
    )


def _stop_without_schedule(stop_id: int, data: dict[str, Any]) -> Stop:
    return Stop(
        stop_id=stop_id,
        stop_name=to_text(data.get("stopName")) or "Unknown",
        stop_address=to_text(data.get("address")) or "Unknown",
        stop_coordinates=to_coordinates(data.get("geometry")),
        stop_lines=_parse_items(data.get("lines"), _parse_nearby_line, "line"),
    )


def parse_nearby_stop(stop_id: int, response: dict[str, Any]) -> Stop | None:
    """Return the requested stop of an ARROUNDSTOP response, or None."""
    data = next(
        (
            stop
            for stop in _read_list(response, "data", f"stops near {stop_id}")
            if isinstance(stop, dict) and to_int(stop.get("stopId")) == to_int(stop_id)
        ),
        None,
    )
    return None if data is None else _stop_without_schedule(stop_id, data)


def _parse_stop_with_distance(data: dict[str, Any]) -> NearbyStop | None:
    stop_id = to_int(data.get("stopId"))
    distance = to_int(data.get("metersToPoint"))
    if stop_id is None or distance is None:
        return None
    return NearbyStop(stop=_stop_without_schedule(stop_id, data), distance=distance)


def parse_nearby_stops(response: dict[str, Any]) -> list[NearbyStop]:
    """Return the stops of an ARROUNDXY response, in the order of the API."""
    stops = _read_list(response, "data", "stops near a point")
    return _parse_items(stops, _parse_stop_with_distance, "stop")


def _parse_arrival(data: dict[str, Any]) -> BusArrival | None:
    line_number = to_text(data.get("line"))
    estimate = to_int(data.get("estimateArrive"))
    has_invalid_estimate = data.get("estimateArrive") is not None and estimate is None
    if not line_number or has_invalid_estimate:
        return None
    return BusArrival(
        line=line_number,
        bus_id=to_int(data.get("bus")) or 0,
        destination=to_text(data.get("destination")),
        coordinates=to_coordinates(data.get("geometry")),
        estimate_arrive_sec=estimate,
        distance_bus=to_int(data.get("DistanceBus")),
        is_head=to_text(data.get("isHead")).lower() == "true",
        deviation=to_int(data.get("deviation")) or 0,
        position_type_bus=to_text(data.get("positionTypeBus")) or "0",
    )


def parse_arrivals(response: dict[str, Any]) -> list[BusArrival]:
    """Return the buses of an ARRIVAL response, in the order of the API."""
    container = _read_container(response, "arrivals")
    if container is None:
        return []
    if "Arrive" not in container:
        raise APIResponseError('Unexpected structure in arrivals: "Arrive" is missing')
    arrivals = _read_list(container, "Arrive", "arrivals")
    return _parse_items(arrivals, _parse_arrival, "bus arrival")


def _without_code(value: Any) -> str | None:
    """Return "Parada suprimida" from "08 - Parada suprimida".

    The code can have a subcode: "05.01 - Desvío programado (L-V)".
    """
    return _CODE.sub("", to_text(value)).strip() or None


def _parse_incident(data: dict[str, Any]) -> Incident | None:
    incident_id = to_text(data.get("guid"))
    title = html_to_text(data.get("title"))
    if not incident_id or not title:
        return None
    category = data.get("category")
    lines = category if isinstance(category, list) else [category]
    enclosure = data.get("enclosure")
    document = enclosure.get("@url") if isinstance(enclosure, dict) else None
    return Incident(
        incident_id=incident_id,
        title=title,
        description=html_to_text(data.get("description")),
        lines=[line for line in map(to_text, lines) if line],
        start=to_madrid_datetime(data.get("rssAfectaDesde")),
        end=to_madrid_datetime(data.get("rssAfectaHasta")),
        cause=_without_code(data.get("GoogleTransitCause")),
        effect=_without_code(data.get("GoogleTransitEffect")),
        url=to_text(document) or to_text(data.get("link")) or None,
    )


def parse_incidents(response: dict[str, Any]) -> list[Incident]:
    """Return the service alerts of an INCIDENTS response."""
    container = _read_container(response, "incidents") or {}
    items = _read_list(container, "item", "incidents")
    return _parse_items(items, _parse_incident, "incident")


def _parse_bike_station(data: dict[str, Any]) -> BikeStation | None:
    station_id = to_int(data.get("id"))
    number = to_text(data.get("number"))
    if station_id is None or not number:
        return None
    # The documentation says that no_available=1 means "enable", but every station
    # with that value has no bikes, no free docks and the "unavailable" light.
    is_available = to_int(data.get("no_available")) != 1 and (
        to_int(data.get("activate")) != 0
    )
    return BikeStation(
        station_id=station_id,
        number=number,
        name=to_text(data.get("name")),
        address=to_text(data.get("address")),
        coordinates=to_coordinates(data.get("geometry")),
        bikes=to_int(data.get("dock_bikes")) or 0,
        free_bases=to_int(data.get("free_bases")) or 0,
        total_bases=to_int(data.get("total_bases")) or 0,
        is_available=is_available,
    )


def parse_bike_stations(response: dict[str, Any]) -> list[BikeStation]:
    """Return the BiciMAD stations of a STATIONS response."""
    stations = _read_list(response, "data", "BiciMAD stations")
    return _parse_items(stations, _parse_bike_station, "BiciMAD station")
