"""Expose accounts, evaluator tokens and the MCP endpoint over HTTP.

Run ``uvicorn twiggy.api:create_app --factory``. The database path comes from
``TWIGGY_DATABASE`` and defaults to ``twiggy.db``. ``TWIGGY_ALLOWED_ORIGINS``
lists extra browser origins for ``/mcp``, separated by commas.
``TWIGGY_STAGE_SECONDS`` sets how long a new order stays in each stage.
"""
import os
import time
from contextlib import asynccontextmanager, closing
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.routing import Route

from twiggy import accounts, mcp_server, orders
from twiggy.database import open_database


class EvalProfile(BaseModel):
    """Describe the evaluator's profile. Unknown extra fields are ignored."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[Annotated[str, Field(max_length=40)]] = Field(max_length=50)
    city: str = Field(max_length=40)
    budget: float | None = Field(None, description="Rupees. Defaults to 500.")
    address: str | None = Field(None, max_length=300)
    lat: float | None = None
    lng: float | None = None


class ProfileInput(EvalProfile):
    """Describe a complete user profile. A misspelled field is an error."""

    model_config = ConfigDict(extra="forbid")


class Profile(BaseModel):
    """Return the caller's stored profile."""

    email: str | None
    diet: str
    allergens: list[str]
    city: str
    address: str | None
    lat: float
    lng: float
    budget: int


class Login(BaseModel):
    """Carry an email and password."""

    model_config = ConfigDict(strict=True, extra="forbid")

    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class SignUp(Login):
    """Carry login details and the first profile."""

    profile: ProfileInput


class Token(BaseModel):
    """Return a bearer token."""

    token: str


UNAUTHORIZED = "Missing, invalid or expired token"


class BearerOnly:
    """Let an ASGI application see only requests with a current bearer token.

    The user ID is placed in ``request.state.user_id``. Every request is checked,
    so a token revoked or expired mid-conversation stops working at once.
    """

    def __init__(self, app, database, clock):
        self.app, self.database, self.clock = app, database, clock

    def _user(self, authorization):
        """Return the user for an Authorization header, or None."""
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return None
        with closing(open_database(self.database, create=False)) as db:
            return accounts.authenticate(db, token.strip(), now=self.clock())

    async def __call__(self, scope, receive, send):
        """Forward an authenticated request or answer 401."""
        user_id = await run_in_threadpool(self._user, Headers(scope=scope).get("authorization", ""))
        if user_id is None:
            response = JSONResponse({"detail": UNAUTHORIZED}, 401, {"WWW-Authenticate": "Bearer"})
            await response(scope, receive, send)
            return
        scope.setdefault("state", {})["user_id"] = user_id
        await self.app(scope, receive, send)


class NoStore:
    """Keep tokens, profiles and tool results out of shared and browser caches."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        """Add the header without buffering the response."""
        async def send_uncached(message):
            """Set Cache-Control unless the response already chose one."""
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).setdefault("Cache-Control", "no-store")
            await send(message)
        await self.app(scope, receive, send_uncached)


def create_app(database=None, clock=time.time):
    """Build the HTTP application.

    Parameters
    ----------
    database : str, pathlib.Path or None, optional
        SQLite file. Defaults to ``TWIGGY_DATABASE`` or ``twiggy.db``.
    clock : callable, optional
        Returns Unix time in seconds. Tests replace it to check expiry.

    Returns
    -------
    fastapi.FastAPI
        Application whose protected routes derive the user only from the bearer.

    Raises
    ------
    ValueError
        If ``TWIGGY_STAGE_SECONDS`` is not a number above zero.
    """
    database = database or os.environ.get("TWIGGY_DATABASE", "twiggy.db")
    bearer = HTTPBearer(auto_error=False)
    origins = os.environ.get("TWIGGY_ALLOWED_ORIGINS", "").split(",")
    stage_seconds = float(os.environ.get("TWIGGY_STAGE_SECONDS", orders.STAGE_SECONDS))
    if not 0 < stage_seconds < float("inf"):
        raise ValueError("TWIGGY_STAGE_SECONDS must be a number above zero")
    server = mcp_server.build_server(database, clock, stage_seconds)
    server.streamable_http_app(**mcp_server.http_options(filter(None, map(str.strip, origins))))

    @asynccontextmanager
    async def lifespan(app):
        """Create missing tables and keep one connection open.

        SQLite checkpoints its log whenever the last connection closes. Holding
        one open avoids that work after every request.
        """
        with closing(open_database(database)):
            async with server.session_manager.run():
                yield

    app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(NoStore)
    endpoint = BearerOnly(server.session_manager.handle_request, database, clock)
    # Serve both spellings directly. A redirect could change scheme behind a proxy.
    app.router.routes += [Route(path, endpoint) for path in ("/mcp", "/mcp/")]

    def connection():
        """Give each request its own database connection."""
        with closing(open_database(database, create=False)) as opened:
            yield opened

    Database = Annotated[object, Depends(connection)]

    def current_token(db: Database,
                      sent: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        """Return the caller's user ID and token, or answer 401."""
        user_id = accounts.authenticate(db, sent.credentials, now=clock()) if sent else None
        if user_id is None:
            raise HTTPException(401, UNAUTHORIZED,
                                headers={"WWW-Authenticate": "Bearer"})
        return user_id, sent.credentials

    Caller = Annotated[tuple, Depends(current_token)]

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        """Describe invalid input without repeating it, since it may hold a password."""
        problems = (".".join(map(str, item["loc"][1:])) + ": " + item["msg"]
                    for item in error.errors())
        return JSONResponse({"detail": "; ".join(problems)}, 422)

    @app.exception_handler(accounts.AccountError)
    async def rejected_account(request: Request, error: accounts.AccountError):
        """Map a rejected account operation to its HTTP status."""
        statuses = {accounts.EmailTaken: 409, accounts.InvalidCredentials: 401,
                    accounts.TooManyAttempts: 429}
        return JSONResponse({"detail": str(error)}, statuses.get(type(error), 422))

    @app.get("/logo.svg", include_in_schema=False)
    def logo():
        """Serve the Twiggy logo."""
        return FileResponse(mcp_server.LOGO, headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/docs", include_in_schema=False)
    def request_docs():
        """Show the interactive request reference with the Twiggy logo."""
        return get_swagger_ui_html(openapi_url="/openapi.json", title=app.title,
                                   swagger_favicon_url="/logo.svg")

    @app.post("/api/eval/token")
    def eval_token(body: EvalProfile, db: Database) -> Token:
        """Create a fresh evaluator user and return its bearer token."""
        profile = accounts.normalize_profile(**body.model_dump())
        user_id = accounts.create_user(db, profile, now=clock())
        return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.post("/api/auth/signup", status_code=201)
    def sign_up(body: SignUp, db: Database) -> Token:
        """Register a user with a profile and return a bearer token."""
        profile = accounts.normalize_profile(**body.profile.model_dump())
        user_id = accounts.create_user(db, profile, email=body.email, password=body.password,
                                       now=clock())
        return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.post("/api/auth/login")
    def log_in(body: Login, db: Database) -> Token:
        """Exchange an email and password for a new bearer token."""
        user_id = accounts.log_in(db, body.email, body.password, now=clock())
        return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.post("/api/auth/logout", status_code=204)
    def log_out(caller: Caller, db: Database) -> None:
        """Revoke the bearer token used for this request."""
        accounts.revoke_token(db, caller[1])

    @app.get("/api/profile")
    def read_profile(caller: Caller, db: Database) -> Profile:
        """Return the caller's own profile."""
        return Profile(**accounts.get_profile(db, caller[0]))

    @app.put("/api/profile")
    def update_profile(body: ProfileInput, caller: Caller, db: Database) -> Profile:
        """Replace the caller's whole profile and return the stored result."""
        accounts.replace_profile(db, caller[0], accounts.normalize_profile(**body.model_dump()))
        return Profile(**accounts.get_profile(db, caller[0]))

    return app
