from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class IncidentStatus(Enum):
    """Validity of an incident at a given moment."""

    ACTIVE = "active"
    UPCOMING = "upcoming"
    FINISHED = "finished"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Incident:
    """Service alert published by EMT: detours, moved or cancelled stops...

    Attributes:
        incident_id: Unique identifier of the incident.
        title: Short summary.
        description: Full text, without HTML.
        lines: Public codes of the affected lines. EMT also uses this field for a
            few values that are not lines, such as "Info. Diurno".
        start: Moment from which the service is affected.
        end: Moment until which the service is affected.
        cause: Reason, without its numeric code ("Obras").
        effect: Consequence, without its numeric code ("Parada suprimida").
        url: Link to the document with the details.
    """

    incident_id: str
    title: str
    description: str = ""
    lines: list[str] = field(default_factory=list)
    start: datetime | None = None
    end: datetime | None = None
    cause: str | None = None
    effect: str | None = None
    url: str | None = None

    def affects(self, line_number: str) -> bool:
        """Whether the line is affected. "1" and "001" are different lines."""
        return line_number in self.lines

    def status_at(self, moment: datetime) -> IncidentStatus:
        """Return the validity of the incident at a moment with time zone.

        Incidents without dates, or that end before they start, are UNKNOWN: EMT
        publishes some of them and there is no safe way to guess the right dates.
        """
        if self.start is None and self.end is None:
            return IncidentStatus.UNKNOWN
        if self.start and self.end and self.start > self.end:
            return IncidentStatus.UNKNOWN
        if self.start and moment < self.start:
            return IncidentStatus.UPCOMING
        if self.end and moment > self.end:
            return IncidentStatus.FINISHED
        return IncidentStatus.ACTIVE
