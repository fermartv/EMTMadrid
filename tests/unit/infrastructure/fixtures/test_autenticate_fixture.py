from datetime import UTC, datetime, timedelta
from typing import Any

from emt_madrid.infrastructure.emt_api_client import Credentials

EMAIL = "email"
PASSWORD = "password"

CREDENTIALS = Credentials(email=EMAIL, password=PASSWORD)
TOKEN = "12345678-abcd-1234-abcd-1234567890ab"

now_plus_1h = int((datetime.now(UTC) + timedelta(days=1)).timestamp() * 1000)

# Response for endpoint "v1/mobilitylabs/user/login/" when the server extends
# an existing cached token: same token, validity renewed.
LOGIN_EXTENDED_TOKEN_RESPONSE: dict[str, Any] = {
    "code": "01",
    "description": "Token extend  into control-cache Data recovered OK",
    "datetime": "2025-07-16T18:06:12.978943",
    "data": [
        {
            "nameApp": "OPENAPI MobilityLabs",
            "levelApp": 0,
            "updatedAt": "2023-07-11T23:32:21.6470000",
            "userName": "username",
            "lastUpdate": {"$date": 1752599387945},
            "idUser": "98765432-abcd-1234-abcd-1234567890ab",
            "priv": "U",
            "tokenSecExpiration": 86399,
            "email": "username@mail.com",
            "tokenDteExpiration": {"$date": now_plus_1h},
            "flagAdvise": True,
            "modeSession": "app",
            "deviceModel": "no_model",
            "accessToken": TOKEN,
            "apiCounter": {
                "current": 0,
                "dailyUse": 20000,
                "owner": 0,
                "licenceUse": "Please mention EMT Madrid MobilityLabs as data source. Thank you and enjoy!",
                "aboutUses": "If you need to extend the daily use of this API, please, register your App in Mobilitylabs and use your own X-ClientId and  passKey instead of generic login (more info in https://mobilitylabs.emtmadrid.es/doc/new-app and https://apidocs.emtmadrid.es/#api-Block_1_User_identity-login)",
            },
            "username": "username",
        }
    ],
}

USER_NOT_FOUND_RESPONSE = {
    "code": "92",
    "description": "Error: User not found (lapsed: 138 millsecs)",
    "datetime": "2025-07-16T18:13:59.692855",
    "data": [],
}

INVALID_PASSWORD_RESPONSE = {
    "code": "89",
    "description": "Error: Invalid user or Password (lapsed: 68 millsecs)",
    "datetime": "2025-07-16T18:14:43.434401",
    "data": [],
}

LOGIN_EXPIRED_TOKEN_RESPONSE = {
    "code": "01",  # token extended from cache, but expiration date in the past
    "description": "Token extend  into control-cache Data recovered OK",
    "datetime": "2025-07-16T18:06:12.978943",
    "data": [
        {
            "nameApp": "OPENAPI MobilityLabs",
            "levelApp": 0,
            "updatedAt": "2023-07-11T23:32:21.6470000",
            "userName": "username",
            "lastUpdate": {"$date": 1751652984945},
            "idUser": "98765432-abcd-1234-abcd-1234567890ab",
            "priv": "U",
            "tokenSecExpiration": 86399,
            "email": "username@mail.com",
            "tokenDteExpiration": {"$date": 1751652984945},
            "flagAdvise": True,
            "modeSession": "app",
            "deviceModel": "no_model",
            "accessToken": TOKEN,
            "apiCounter": {
                "current": 0,
                "dailyUse": 20000,
                "owner": 0,
                "licenceUse": "Please mention EMT Madrid MobilityLabs as data source. Thank you and enjoy!",
                "aboutUses": "If you need to extend the daily use of this API, please, register your App in Mobilitylabs and use your own X-ClientId and  passKey instead of generic login (more info in https://mobilitylabs.emtmadrid.es/doc/new-app and https://apidocs.emtmadrid.es/#api-Block_1_User_identity-login)",
            },
            "username": "username",
        }
    ],
}

API_LIMIT_EXCEEDED_RESPONSE = {
    "code": "98",
    "description": "Limit use API reached, please, contact with mobilitylabs@emtmadrid.es (lapsed: 691 millsecs)",
    "datetime": "2025-07-17T17:42:02.261385",
    "data": [],
}

# Real response captured from the live API (issue #18): first login issues a
# fresh token instead of extending a cached one. Personal data redacted.
LOGIN_REGISTER_RESPONSE: dict[str, Any] = {
    "code": "00",
    "description": "Register user: emtlabs with token: token  Data recovered OK",
    "datetime": "2026-12-29T12:13:02.733254",
    "data": [
        {
            "updatedAt": "2026-12-29T11:10:45.5970000",
            "username": "user",
            "accessToken": TOKEN,
            "email": "user@email.tld",
            "idUser": "user_id",
            "tokenSecExpiration": 86399,
            "apiCounter": {
                "current": 0,
                "dailyUse": 20000,
                "owner": 0,
                "licenceUse": "Please mention EMT Madrid MobilityLabs as data source. Thank you and enjoy!",
                "aboutUses": "If you need to extend the daily use of this API, please, register your App in Mobilitylabs and use your own X-ClientId and  passKey instead of generic login (more info in https://mobilitylabs.emtmadrid.es/doc/new-app and https://apidocs.emtmadrid.es/#api-Block_1_User_identity-login)",
            },
            "nameApp": "OPENAPI MobilityLabs",
        }
    ],
}
