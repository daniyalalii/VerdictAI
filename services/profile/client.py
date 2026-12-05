import json
from typing import Protocol

from services.contracts import Profile, ProfileFields
from services.http_client import get_json, post_json

IDENTITY_LOOKUP_TIMEOUT = 3.0
PASSWORD_OPERATION_TIMEOUT = 8.0


class IdentityAccess(Protocol):
    def register(self, email: str, password: str) -> bool: ...
    def login(self, email: str, password: str) -> str | None: ...
    def owner(self, token: str) -> str | None: ...
    def profile(self, user_id: str) -> Profile | None: ...
    def update_profile(self, user_id: str, fields: ProfileFields) -> Profile: ...


class IdentityUnavailable(Exception):
    pass


class IdentityClient:
    def __init__(self, url: str):
        self.url = url.rstrip("/")

    def post(self, path: str, body: dict, *, timeout: float = IDENTITY_LOOKUP_TIMEOUT) -> dict:
        try:
            payload = json.loads(post_json(self.url + path, json.dumps(body), timeout))
            if not isinstance(payload, dict):
                raise ValueError("Unexpected identity service response")
            return payload
        except (OSError, ValueError) as error:
            raise IdentityUnavailable from error

    def register(self, email: str, password: str) -> bool:
        value = self.post("/register", {"email": email, "password": password}, timeout=PASSWORD_OPERATION_TIMEOUT)
        return value.get("registered") is True

    def login(self, email: str, password: str) -> str | None:
        value = self.post("/login", {"email": email, "password": password}, timeout=PASSWORD_OPERATION_TIMEOUT)
        token = value.get("token")
        return token if isinstance(token, str) else None

    def owner(self, token: str) -> str | None:
        value = self.post("/session", {"token": token}).get("user_id")
        return value if isinstance(value, str) else None

    def profile(self, user_id: str) -> Profile | None:
        try:
            value = json.loads(get_json(self.url + "/profile/" + user_id, IDENTITY_LOOKUP_TIMEOUT))
            return None if value is None else Profile.model_validate(value)
        except (OSError, ValueError) as error:
            raise IdentityUnavailable from error

    def update_profile(self, user_id: str, fields: ProfileFields) -> Profile:
        return Profile.model_validate(self.post("/profile/" + user_id, fields.model_dump(mode="json")))
