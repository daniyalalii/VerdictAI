import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Path
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field, SecretStr

from services.contracts import Contract, Profile, ProfileFields
from services.profile.identity import Identity
from services.profile.repository import Database

UserID = Annotated[str, Path(pattern=r"^[a-f0-9]{32}$")]


class Credentials(Contract):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=10, max_length=128)


class Session(Contract):
    token: SecretStr = Field(max_length=128)


def create_app(database: Database) -> FastAPI:
    service = Identity(database)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(database.migrate)
        yield

    app = FastAPI(title="VerdictAI profile and session service", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: object, __: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Invalid account or profile input"}, status_code=422)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str]:
        with database.connection() as connection:
            connection.execute("SELECT 1 FROM migrations")
        return {"status": "ok"}

    @app.post("/register")
    def register(credentials: Credentials) -> dict[str, bool]:
        return {"registered": service.register(credentials.email, credentials.password.get_secret_value())}

    @app.post("/login")
    def login(credentials: Credentials) -> dict[str, str | None]:
        return {"token": service.login(credentials.email, credentials.password.get_secret_value())}

    @app.post("/session")
    def session(credentials: Session) -> dict[str, str | None]:
        return {"user_id": service.owner(credentials.token.get_secret_value())}

    @app.get("/profile/{user_id}")
    def profile(user_id: UserID) -> Profile | None:
        return service.profile(user_id)

    @app.post("/profile/{user_id}")
    def update(user_id: UserID, fields: ProfileFields) -> Profile:
        return service.update_profile(user_id, fields)

    return app


app = create_app(Database(os.environ.get("VERDICT_DATABASE", "var/verdictai.sqlite3")))
