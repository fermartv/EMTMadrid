import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from emt_madrid.domain.exceptions import (
    APILimitExceededError,
    APIResponseError,
    AuthenticationError,
    InvalidCredentialsError,
    InvalidTokenError,
)
from emt_madrid.infrastructure.api_response import describe_response, is_token_rejected
from emt_madrid.infrastructure.emt_api_endpoints import Auth
from emt_madrid.infrastructure.http_client import HTTPClient
from emt_madrid.infrastructure.parsing import first_dict, to_int, to_text


class Credentials:
    """Stores and validates user credentials for EMT API authentication.

    This class is responsible for holding the email and password required for
    authenticating with the EMT API and ensuring they are valid.

    Args:
        email: User's email address for authentication
        password: User's password for authentication

    Raises:
        InvalidCredentialsError: If either email or password is empty
    """

    def __init__(self, email: str, password: str) -> None:
        """Initialize Credentials object."""
        self.email = email
        self.password = password
        self._verify()

    def _verify(self) -> None:
        """Verify that both email and password are provided and not empty."""
        if not self.email or not self.password:
            raise InvalidCredentialsError(
                "Email and password must be provided and cannot be empty"
            )


class Token:
    """Manages the authentication token and its expiration.

    This class handles the storage and validation of the authentication token
    used for API requests, including checking if the token has expired.
    """

    def __init__(self) -> None:
        """Initialize Token object."""
        self.token: str | None = None
        self.expires_at: datetime | None = None

    @property
    def is_expired(self) -> bool:
        """Check if the token has expired."""
        return self.expires_at is not None and self.expires_at < datetime.now(UTC)


class EMTAuthenticatedClient:
    """Client for making authenticated requests to the EMT API.

    This client handles authentication and token management, automatically
    refreshing tokens when they expire or when the API rejects them. Simultaneous
    requests share a single login.

    Args:
        http_client: An instance of HTTPClient for making HTTP requests
        credentials: User credentials for authentication
    """

    def __init__(self, http_client: HTTPClient, credentials: Credentials) -> None:
        """Initialize EMTAuthenticatedClient object."""
        self._http_client: HTTPClient = http_client
        self._credentials: Credentials = credentials
        self._token: Token = Token()
        self._login_task: asyncio.Task[None] | None = None

    async def login(self) -> None:
        """Log in, or wait for the login in progress if there is one.

        Raises:
            InvalidCredentialsError: If the email or the password are wrong
            APILimitExceededError: If the API limit is exceeded
            APIResponseError: If the response is not the expected one
            EMTConnectionError: If the API cannot be reached
        """
        if self._login_task is None:
            self._login_task = asyncio.create_task(self._authenticate())
            self._login_task.add_done_callback(self._forget_login)
        # Without the shield, cancelling one request would cancel the login that
        # the others are waiting for.
        await asyncio.shield(self._login_task)

    def _forget_login(self, task: asyncio.Task[None]) -> None:
        self._login_task = None
        if not task.cancelled():
            # Mark the error as retrieved in case every waiter was cancelled.
            task.exception()

    async def _authenticate(self) -> None:
        """Request an access token with the stored credentials."""
        headers = {
            **Auth.LOGIN["headers"],
            "email": self._credentials.email,
            "password": self._credentials.password,
        }
        responses = Auth.LOGIN["responses"]

        try:
            response = await self._http_client.exchange(
                method=Auth.LOGIN["method"],
                endpoint=Auth.LOGIN["endpoint"],
                headers=headers,
            )
        except InvalidTokenError as e:
            raise AuthenticationError("The EMT API rejected the login") from e

        code = response.get("code")
        details = describe_response(response)
        if code in (responses["invalid_password"], responses["user_does_not_exist"]):
            raise InvalidCredentialsError(f"Invalid email or password. {details}")
        if code == responses["api_limit_exceeded"]:
            raise APILimitExceededError(f"API rate limit exceeded at login. {details}")
        if code not in (responses["token_extended"], responses["token_registered"]):
            raise APIResponseError(f"Unexpected response from login. {details}")

        login_data = first_dict(response.get("data"))
        token = to_text(login_data.get("accessToken"))
        if not token:
            raise APIResponseError(f"Login did not return an access token. {details}")

        self._token.token = token
        self._token.expires_at = _get_expiration(login_data)

    async def _get_token(self) -> str:
        if self._token.token is None or self._token.is_expired:
            await self.login()
        if self._token.token is None:
            raise AuthenticationError("Authentication did not return an access token")
        return self._token.token

    def _discard_token(self, token: str) -> None:
        """Forget a rejected token, unless another request already renewed it."""
        if self._token.token == token:
            self._token.token = None

    async def exchange(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Make an authenticated HTTP request to the EMT API.

        If the API rejects the token before its expiration date, the client logs in
        again and repeats the request once.

        Args:
            method: HTTP method (e.g., 'GET', 'POST', 'PUT', 'DELETE')
            endpoint: API endpoint path (relative to the base URL)
            params: Optional query parameters to include in the request
            data: Optional request body data (for POST/PUT requests)
            headers: Optional additional headers to include in the request

        Returns:
            dict: The parsed JSON response from the API

        Raises:
            InvalidCredentialsError: If the email or the password are wrong
            AuthenticationError: If the API also rejects a new token
            APILimitExceededError: If the API limit is exceeded
            APIResponseError: If the response is not the expected one
            EMTConnectionError: If the API cannot be reached
        """
        token = await self._get_token()
        try:
            return await self._send(method, endpoint, params, data, headers, token)
        except InvalidTokenError:
            self._discard_token(token)

        token = await self._get_token()
        try:
            return await self._send(method, endpoint, params, data, headers, token)
        except InvalidTokenError:
            self._discard_token(token)
            raise

    async def _send(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None,
        data: dict[str, Any] | str | None,
        headers: dict[str, str] | None,
        token: str,
    ) -> dict[str, Any]:
        response = await self._http_client.exchange(
            method, endpoint, params, data, {**(headers or {}), "accessToken": token}
        )
        if is_token_rejected(response):
            raise InvalidTokenError(
                f"The EMT API rejected the access token. {describe_response(response)}"
            )
        return response


def _get_expiration(login_data: dict[str, Any]) -> datetime | None:
    """Return when the token expires, or None if the API does not say it clearly.

    A token recovered from the cache of the API has an absolute date, while a new
    one only has its lifetime in seconds.
    """
    absolute = login_data.get("tokenDteExpiration")
    milliseconds = to_int(absolute.get("$date")) if isinstance(absolute, dict) else None
    seconds = to_int(login_data.get("tokenSecExpiration"))
    try:
        if milliseconds is not None:
            return datetime.fromtimestamp(milliseconds / 1000, UTC)
        if seconds is not None:
            return datetime.now(UTC) + timedelta(seconds=seconds)
    except (ValueError, OverflowError, OSError):
        return None
    return None
