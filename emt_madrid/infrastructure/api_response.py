"""Interpretation of the result codes that the EMT API puts in every response."""

import re
from typing import Any

from emt_madrid.domain.exceptions import (
    APILimitExceededError,
    APIResponseError,
    AuthenticationError,
    StopNotFoundError,
)

_TOKEN_REJECTED_CODE = "80"
_SENSITIVE_PATTERN = re.compile(
    r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[^\s@:]+@[^\s@]+\.\w+", re.IGNORECASE
)


def get_description(response: dict[str, Any]) -> str:
    """Return the description of a response without tokens nor emails.

    The API sends either a text or a list of texts by language, such as
    ``[{"ES": "..."}, {"EN": "..."}]``.
    """
    description = response.get("description")
    if isinstance(description, list):
        texts = []
        for item in description:
            texts.extend(item.values() if isinstance(item, dict) else [item])
        description = " / ".join(str(text) for text in texts)
    return _SENSITIVE_PATTERN.sub("***", str(description or "").strip())


def describe_response(response: dict[str, Any]) -> str:
    """Return the code and description of a response for error messages."""
    code = f"Code: {response.get('code')}"
    description = get_description(response)
    return f"{code}. {description}" if description else code


def is_token_rejected(response: dict[str, Any]) -> bool:
    """Whether the API rejected the access token of the request.

    Code 80 is ambiguous: the arrivals endpoint also uses it for stops that do not
    exist. Only the description tells them apart: "Error, token ... not found in
    cache" against "Bus Stop disabled or not exists".
    """
    return (
        response.get("code") == _TOKEN_REJECTED_CODE
        and "token" in get_description(response).lower()
    )


def check_response(
    response: Any, responses: dict[str, str], subject: str, stop_id: int | None = None
) -> str:
    """Raise the exception that matches the code of a response.

    Args:
        response: Body of the response
        responses: Meaning of each code in the endpoint, by name
        subject: What was requested, for the error messages
        stop_id: Requested stop, if any

    Returns:
        The name of the code in ``responses`` when it is not an error
    """
    if not response or not isinstance(response, dict):
        raise APIResponseError(f"Invalid response for {subject}: not a JSON object")

    code = response.get("code")
    meaning = next((name for name, value in responses.items() if value == code), None)
    details = describe_response(response)

    match meaning:
        case "api_limit_exceeded":
            raise APILimitExceededError(
                f"API rate limit exceeded for {subject}. {details}"
            )
        case "stop_not_found":
            raise StopNotFoundError(stop_id, f"Stop {stop_id} not found. {details}")
        case "invalid_token":
            raise AuthenticationError(f"Token rejected for {subject}. {details}")
        case None:
            raise APIResponseError(f"Unexpected response for {subject}. {details}")
        case _:
            return meaning
