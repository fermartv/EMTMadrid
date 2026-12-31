from typing import Any
from urllib.parse import urljoin

import aiohttp

from emt_madrid.domain.exceptions import (
    APILimitExceededError,
    APIResponseError,
    EMTConnectionError,
    InvalidTokenError,
)
from emt_madrid.infrastructure.emt_api_config import EMTAPIConfig


class HTTPClient:
    """
    HTTP client for making requests to the EMT API.

    It is the only place that knows about aiohttp errors: everything it raises is
    a domain exception that keeps the original error as its cause.

    Args:
        config: EMTAPIConfig object containing API configuration
        session: Optional aiohttp.ClientSession to use for HTTP requests
    """

    def __init__(
        self, config: EMTAPIConfig, session: aiohttp.ClientSession | None = None
    ) -> None:
        """Initialize HTTPClient with default base URL"""
        self.session: aiohttp.ClientSession | None = session
        self.base_url: str = config.BASE_URL
        self._timeout = aiohttp.ClientTimeout(
            total=getattr(config, "TIMEOUT_SECONDS", EMTAPIConfig.TIMEOUT_SECONDS)
        )

    async def exchange(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """
        Make an HTTP request with the specified method

        Args:
            method: HTTP method (GET, POST, PUT, DELETE, etc.)
            endpoint: Endpoint URL (can be relative if base_url is set)
            params: Query parameters
            data: Request body data
            headers: Request headers

        Returns:
            Response JSON data as dictionary

        Raises:
            EMTConnectionError: If the API cannot be reached, takes too long or
                answers with an HTTP 5xx
            InvalidTokenError: If the API answers with an HTTP 401
            APILimitExceededError: If the API answers with an HTTP 429
            APIResponseError: If the API answers with any other HTTP 4xx or with
                something that is not a JSON object
        """
        session = self.session
        if session is None:
            raise RuntimeError("HTTPClient session is not initialized")

        url = urljoin(self.base_url, endpoint)

        try:
            async with session.request(
                method=method,
                url=url,
                params=params,
                json=data if isinstance(data, dict) else None,
                data=data if not isinstance(data, dict) else None,
                headers=headers,
                timeout=self._timeout,
            ) as response:
                response.raise_for_status()
                body = await response.json(content_type=None)
        except aiohttp.ClientResponseError as e:
            raise _translate_http_status(e, endpoint) from e
        except TimeoutError as e:
            raise EMTConnectionError(
                f"The EMT API took too long to answer ({endpoint})"
            ) from e
        except aiohttp.ClientError as e:
            raise EMTConnectionError(
                f"Could not reach the EMT API ({endpoint}): {e}"
            ) from e
        except ValueError as e:
            raise APIResponseError(
                f"The EMT API answered with invalid JSON ({endpoint})"
            ) from e

        if not isinstance(body, dict):
            raise APIResponseError(
                f"The EMT API did not answer with a JSON object ({endpoint})"
            )
        return body


def _translate_http_status(
    error: aiohttp.ClientResponseError, endpoint: str
) -> Exception:
    """Return the domain exception for an HTTP error status."""
    detail = f"HTTP {error.status} {error.message} ({endpoint})"
    if error.status == 401:
        return InvalidTokenError(f"The EMT API rejected the access token: {detail}")
    if error.status == 429:
        return APILimitExceededError(f"API rate limit exceeded: {detail}")
    if error.status >= 500:
        return EMTConnectionError(f"The EMT API is not available: {detail}")
    return APIResponseError(f"The EMT API rejected the request: {detail}")
