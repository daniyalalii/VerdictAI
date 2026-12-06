from datetime import timedelta
from hashlib import scrypt, sha256
from hmac import compare_digest
from secrets import token_bytes, token_urlsafe
from uuid import uuid4

from services.contracts import Profile, ProfileFields, now
from services.profile.repository import Database


def password_digest(password: str, salt: bytes) -> str:
    return scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024**2).hex()


def token_digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


class Identity:
    def __init__(self, database: Database):
        self.database = database

    def register(self, email: str, password: str) -> bool:
        salt = token_bytes(16)
        password_hash = f"{salt.hex()}:{password_digest(password, salt)}"
        return self.database.create_user(uuid4().hex, email, password_hash)

    def login(self, email: str, password: str) -> str | None:
        record = self.database.credentials(email)
        salt, expected = record[1].split(":") if record else ("00" * 16, "00" * 64)
        matching = compare_digest(password_digest(password, bytes.fromhex(salt)), expected)
        if record is None or not matching:
            return None
        token = token_urlsafe(32)
        self.database.create_session(token_digest(token), record[0], now() + timedelta(hours=12))
        return token

    def owner(self, token: str) -> str | None:
        return self.database.session_owner(token_digest(token))

    def profile(self, user_id: str) -> Profile | None:
        return self.database.profile(user_id)

    def update_profile(self, user_id: str, fields: ProfileFields) -> Profile:
        return self.database.update_profile(user_id, fields)
