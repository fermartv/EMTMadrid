"""The domain models are read-only."""

from dataclasses import FrozenInstanceError

import pytest

from emt_madrid import BusArrival, Line, Stop
from tests.unit.test_data import TestData


@pytest.mark.parametrize(
    ("model", "field"),
    [
        (TestData.a_stop(line_numbers=["1"]), "bus_arrivals"),
        (TestData.a_stop(line_numbers=["1"]).stop_lines[0], "arrival"),
        (TestData.a_bus_arrival(line="1"), "estimate_arrive_sec"),
    ],
    ids=["stop", "line", "bus_arrival"],
)
def test_fields_cannot_be_modified(model: Stop | Line | BusArrival, field: str) -> None:
    with pytest.raises(FrozenInstanceError):
        setattr(model, field, None)
