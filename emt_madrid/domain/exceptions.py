"""Custom exceptions for the EMT Madrid domain."""

from collections.abc import Iterable


class EMTError(Exception):
    """Base exception for all EMT API related errors."""

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or "An unknown EMT error occurred")


class EMTConnectionError(EMTError):
    """Raised when the EMT API cannot be reached or is temporarily down.

    Covers network failures, timeouts and HTTP 5xx responses. Retrying later
    is expected to work.
    """


class AuthenticationError(EMTError):
    """Raised when there is an authentication error with the EMT API."""


class InvalidCredentialsError(AuthenticationError):
    """Raised when the email or the password are wrong.

    Retrying with the same credentials will never work.
    """


class InvalidTokenError(AuthenticationError):
    """Raised when the API rejects the access token of a request."""


class APIResponseError(EMTError):
    """Raised when the API returns an error or an unexpected response."""


class StopNotFoundError(APIResponseError):
    """Raised when the specified bus stop is not found."""

    def __init__(self, stop_id: int | None = None, message: str | None = None) -> None:
        default_message = (
            f"Stop {stop_id} not found" if stop_id is not None else "Stop not found"
        )
        super().__init__(message or default_message)
        self.stop_id = stop_id


class LinesNotFoundError(APIResponseError):
    """Raised when some of the requested lines do not serve the bus stop."""

    def __init__(self, lines: Iterable[str]) -> None:
        self.lines: list[str] = sorted(lines)
        super().__init__(
            "The following lines are not available at this stop: "
            f"{', '.join(self.lines)}"
        )


class BikeStationNotFoundError(APIResponseError):
    """Raised when no BiciMAD station has the specified number."""

    def __init__(self, number: str) -> None:
        super().__init__(f"BiciMAD station {number} not found")
        self.number = number


class APILimitExceededError(APIResponseError):
    """Raised when the API limit is exceeded."""

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or "API rate limit exceeded")
