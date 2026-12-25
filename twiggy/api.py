"""Expose accounts, evaluator tokens, the MCP endpoint and Genie over HTTP.

Run ``uvicorn twiggy.api:create_app --factory``. The database path comes from
``TWIGGY_DATABASE`` and defaults to ``twiggy.db``. ``TWIGGY_ALLOWED_ORIGINS``
lists extra browser origins for ``/mcp``, separated by commas.
``TWIGGY_STAGE_SECONDS`` sets how long a new order stays in each stage.
``GENIE_MODEL`` chooses Genie's model. An OpenRouter model needs ``OPENROUTER_API_KEY``.
A ``groq/`` model needs ``GROQ_API_KEY`` and a ``gemini/`` model needs ``GEMINI_API_KEY``.
A ``bedrock/`` model needs ``BEDROCK_API_KEY`` and uses ``BEDROCK_REGION``.
``GENIE_CHOICES`` lists more models that people may choose in the chat, separated by commas.
``TWIGGY_DAILY_CHATS`` and ``TWIGGY_DAILY_CHATS_EACH`` limit chat messages in a day, for
everyone together and for each user. ``TWIGGY_DEMO_CHATS`` is how many a demo user may send
before signing up. ``AMAZON_CLIENT_ID`` and ``AMAZON_CLIENT_SECRET`` turn on Login with Amazon.
"""
import asyncio
import json
import logging
import os
import re
import signal
import threading
import time
import weakref
from contextlib import asynccontextmanager, closing, contextmanager
from typing import Annotated, Literal

import httpx2
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.routing import Route

from twiggy import accounts, amazon, genie, mcp_server, memory, model, orders, search
from twiggy.database import open_database, serve_database, transaction

LOG = logging.getLogger("twiggy.api")
QUIET_SECONDS = 15
# How soon a viewer sees a cancellation. Stages arrive on time, because their times are known.
LOOK_SECONDS = 1
# How long a model counts as not available when its service does not say how long the limit lasts.
REST_SECONDS = 60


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


class DemoProfile(Profile):
    """Return a demo user's stored profile and how many chat messages are left."""

    demo_messages_left: int


class Login(BaseModel):
    """Carry an email and password."""

    model_config = ConfigDict(strict=True, extra="forbid")

    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class SignUp(Login):
    """Carry login details and the first profile."""

    profile: ProfileInput


class AmazonLogin(BaseModel):
    """Carry what the browser brings back from Amazon."""

    model_config = ConfigDict(strict=True, extra="forbid")

    code: str = Field(min_length=1, max_length=1000)
    verifier: str = Field(pattern=r"^[A-Za-z0-9._~-]{43,128}$", description="Unhashed PKCE secret of this browser.")
    return_address: str = Field(max_length=300, pattern=r"^https?://", description="The address registered at Amazon.")
    profile: ProfileInput | None = Field(None, description="Needed for a new account, unless a demo user signs up.")


class SignInOptions(BaseModel):
    """Say which ways to sign in this server offers."""

    amazon_client_id: str | None = Field(description="Public ID for Login with Amazon, if it is set up.")
    demo_messages: int = Field(description="Chat messages in a demo. 0 means no limit.")


class Token(BaseModel):
    """Return a bearer token."""

    token: str


class ChatMessage(BaseModel):
    """Send one message to Genie, in answer to a known reply."""

    model_config = ConfigDict(strict=True, extra="forbid")

    turn: int = Field(ge=0, description="Finished turns the sender has seen, from the last answer. Start at 0.")
    text: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    model: str | None = Field(None, max_length=200, description="An id from /api/models. The default is the first one.")
    action: Literal["preview"] | None = Field(
        None, description="'preview' shows the order for approval without the AI model. The text is only kept in the chat.")


class ModelChoice(BaseModel):
    """Name one AI model that the chat may use, and say if it can answer now."""

    id: str
    name: str
    available: bool


class PastOrders(BaseModel):
    """List the user's own past orders, the most frequent first, with today's prices and problems.

    An entry with can_order false cannot be ordered as it is. This changes nothing.
    """

    model_config = ConfigDict(extra="forbid")

    restaurant_name: mcp_server.NamePart = Field(None, description="Words in the restaurant name.")
    diet: mcp_server.DietLimit = None
    exclude_allergens: mcp_server.AllergenLimit = []


# Genie's own tool. It is not published at /mcp, which keeps exactly the tools of the ordering contract.
MEMORY_TOOL = {"name": "past_orders", "description": " ".join(PastOrders.__doc__.split()),
               "parameters": {key: value for key, value in PastOrders.model_json_schema().items() if key != "description"}}


class ToolCall(BaseModel):
    """Describe one tool call that Genie made or was refused."""

    tool: str
    arguments: dict
    ok: bool
    note: str | None = Field(description="Why it did not work, if it did not.")
    label: str = Field("", description="What the call was for, in words for the user.")
    result: str | None = Field(None, description="The result in a few words, if it worked.")


class ModelUsage(BaseModel):
    """Count what the model used in one turn. None means it was not reported."""

    model_calls: int
    prompt_tokens: int | None
    completion_tokens: int | None
    cost: float | None = Field(description="US dollars reported by OpenRouter.")


class NamedRestaurant(BaseModel):
    """Name the restaurant of a dish."""

    id: str
    name: str


class NamedDish(BaseModel):
    """Describe a dish that Genie's reply names, with facts from the menu and not from the model."""

    id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    spice_level: int
    allergens: list[str]
    price: int
    rating: float
    eta_minutes: int | None = Field(description="Preparation plus travel, if the search gave it.")
    restaurant: NamedRestaurant


class ChatLimits(BaseModel):
    """Return the limits that the user mentioned in this chat, on top of the saved profile."""

    diet: str | None = None
    allergens: list[str] = []


class ChatAnswer(BaseModel):
    """Return Genie's answer to one message."""

    turn: int = Field(description="Send this number with the next message.")
    reply: str
    kind: Literal["answer", "approval", "placed", "error"] = Field(
        description="'approval' means a yes is awaited. Only 'placed' means that something was ordered.")
    preview: dict | None = Field(description="The cart shown for approval, without its confirmation ID.")
    order: dict | None
    dishes: list[NamedDish] = Field([], description="Dishes named in the reply that this user may order.")
    limits: ChatLimits = Field(ChatLimits(), description="Send these along when the user adds a dish from this chat.")
    calls: list[ToolCall]
    usage: ModelUsage


class ChatLine(BaseModel):
    """Return one side of a finished turn."""

    role: Literal["user", "assistant"]
    text: str
    dishes: list[NamedDish] = []


class ChatHistory(BaseModel):
    """Return the visible conversation."""

    turn: int
    lines: list[ChatLine]
    last: ChatAnswer | None


class LiveTurn:
    """Keep the events of one chat turn, so that any number of connections can follow it from its start.

    The turn does not belong to a connection. A closed page cannot stop it halfway
    through an order.
    """

    def __init__(self):
        self.events, self.finished, self.refusal, self._news = [], False, None, asyncio.Event()

    def tell(self, event):
        """Add an event and wake everyone who follows."""
        self.events.append(event)
        self._news.set()
        self._news = asyncio.Event()

    async def work(self, answering):
        """Finish the turn and end with exactly one ``done`` or ``failed`` event."""
        try:
            last = {"type": "done", "answer": (await answering).model_dump()}
        except HTTPException as error:
            self.refusal = error
            last = {"type": "failed", "status": error.status_code, "detail": error.detail}
        except Exception:
            LOG.exception("A chat turn stopped")
            self.refusal = HTTPException(500, "Genie stopped. Send the same message again")
            last = {"type": "failed", "status": 500, "detail": self.refusal.detail}
        self.finished = True
        self.tell(last)

    async def follow(self):
        """Yield every event in server-sent form, and a comment when nothing happens for a while."""
        seen = 0
        while True:
            for number, event in enumerate(self.events[seen:], seen):
                yield f"id: {number}\nevent: {event['type']}\ndata: {json.dumps(event)}\n\n"
                seen = number + 1
            if self.finished and seen == len(self.events):
                return
            if seen == len(self.events):
                try:
                    await asyncio.wait_for(self._news.wait(), QUIET_SECONDS)
                except TimeoutError:
                    yield ": still working\n\n"

    async def started(self):
        """Wait for the first event. Raise the refusal if the turn never began."""
        while not self.events:
            await self._news.wait()
        if self.refusal and len(self.events) == 1:
            raise self.refusal


async def follow_order(view, seen, look, stopping):
    """Yield each new status of an order in server-sent form until the last one.

    ``look`` reads the order again and returns None once the token has ended, so
    nothing is ever sent for an ended token. The stream also ends when the server
    stops. The viewer then connects again and continues after ``seen``.
    """
    spoke = time.monotonic()
    while True:
        for step in view["steps"]:
            if step["number"] > seen:
                seen, spoke = step["number"], time.monotonic()
                event = {"type": "status", "order_id": view["order_id"], "restaurant": view["restaurant"],
                         "total": view["total"], "status": step["status"], "since": step["since"], "text": step["text"],
                         "can_cancel": view["can_cancel"], "final": view["final"] and step is view["steps"][-1]}
                yield f"id: {view['order_id']}:{seen}\nevent: status\ndata: {json.dumps(event)}\n\n"
        if view["final"]:
            return
        # Only an order that can still be cancelled may change before its next stage.
        pause = min(view["next_in"], LOOK_SECONDS if view["can_cancel"] else QUIET_SECONDS)
        try:
            await asyncio.wait_for(stopping.wait(), max(pause, 0.02))
            return
        except TimeoutError:
            pass
        view = await run_in_threadpool(look, view["order_id"])
        if view is None:
            yield f"event: stopped\ndata: {json.dumps({'type': 'stopped', 'status': 401, 'detail': UNAUTHORIZED})}\n\n"
            return
        if time.monotonic() - spoke >= QUIET_SECONDS:
            spoke = time.monotonic()
            yield ": still following\n\n"


@contextmanager
def hear_stop(stopping):
    """Set an event as soon as the server is told to stop.

    A server first waits for its open connections and only then ends the
    application, so streams that stay open must hear of it earlier.
    """
    before = {}
    if threading.current_thread() is threading.main_thread():
        loop = asyncio.get_running_loop()

        def stop(number, frame):
            """End the streams, then let the server do its own work."""
            loop.call_soon_threadsafe(stopping.set)
            before[number](number, frame)
        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            number = getattr(signal, name, None)
            if number is not None and callable(signal.getsignal(number)):
                before[number] = signal.signal(number, stop)
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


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


def create_app(database=None, clock=time.time, ask_model=None):
    """Build the HTTP application.

    Parameters
    ----------
    database : str, pathlib.Path or None, optional
        SQLite file or PostgreSQL address. Defaults to ``TWIGGY_DATABASE`` or ``twiggy.db``.
    clock : callable, optional
        Returns Unix time in seconds. Tests replace it to check expiry.
    ask_model : callable, dict or None, optional
        Model for :func:`twiggy.genie.take_turn`, or several by name, the default
        first. Defaults to those that ``GENIE_MODEL`` and ``GENIE_CHOICES`` name. One
        whose key is missing is left out. If none is left, chat answers 503.

    Returns
    -------
    fastapi.FastAPI
        Application whose protected routes derive the user only from the bearer.

    Raises
    ------
    ValueError
        If ``TWIGGY_STAGE_SECONDS`` is not a number above zero, a chat limit is
        not a whole number from 0, or only one of the two Amazon settings is filled in.
    """
    database = database or os.environ.get("TWIGGY_DATABASE", "").strip() or "twiggy.db"
    bearer = HTTPBearer(auto_error=False)
    origins = os.environ.get("TWIGGY_ALLOWED_ORIGINS", "").split(",")
    stage_seconds = float(os.environ.get("TWIGGY_STAGE_SECONDS", orders.STAGE_SECONDS))
    if not 0 < stage_seconds < float("inf"):
        raise ValueError("TWIGGY_STAGE_SECONDS must be a number above zero")
    limits = [os.environ.get("TWIGGY_DAILY_CHATS", "").strip() or "0",
              os.environ.get("TWIGGY_DAILY_CHATS_EACH", "").strip() or "0",
              os.environ.get("TWIGGY_DEMO_CHATS", "").strip() or "3"]
    if not all(re.fullmatch("[0-9]{1,9}", limit) for limit in limits):
        raise ValueError("TWIGGY_DAILY_CHATS, TWIGGY_DAILY_CHATS_EACH and TWIGGY_DEMO_CHATS must be whole numbers from 0")
    *limits, demo_limit = [int(limit) for limit in limits]
    amazon_keys = [os.environ.get("AMAZON_CLIENT_ID", "").strip(), os.environ.get("AMAZON_CLIENT_SECRET", "").strip()]
    if any(amazon_keys) and not all(amazon_keys):
        raise ValueError("Set both AMAZON_CLIENT_ID and AMAZON_CLIENT_SECRET, or neither")
    if ask_model is None:
        others = filter(None, map(str.strip, os.environ.get("GENIE_CHOICES", "").split(",")))
        models = model.connect_models([os.environ.get("GENIE_MODEL", "").strip() or model.DEFAULT_MODEL, *others],
                                      os.environ.get("OPENROUTER_API_KEY", "").strip(),
                                      os.environ.get("BEDROCK_API_KEY", "").strip(),
                                      os.environ.get("BEDROCK_REGION", "").strip(),
                                      os.environ.get("GROQ_API_KEY", "").strip(),
                                      os.environ.get("GEMINI_API_KEY", "").strip())
    else:
        models = ask_model if isinstance(ask_model, dict) else {"default": ask_model}
    live, working, resting = {}, set(), {}
    server = mcp_server.build_server(database, clock, stage_seconds)
    server.streamable_http_app(**mcp_server.http_options(filter(None, map(str.strip, origins))))

    @asynccontextmanager
    async def lifespan(app):
        """Prepare the database, then accept requests until the server stops."""
        app.state.stopping = asyncio.Event()
        with serve_database(database), hear_stop(app.state.stopping):
            async with server.session_manager.run():
                yield
                if working:
                    # Turns whose viewer has left still finish and save their result.
                    await asyncio.wait(working)

    app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(NoStore)
    endpoint = BearerOnly(server.session_manager.handle_request, database, clock)
    # Serve both spellings directly. A redirect could change scheme behind a proxy.
    app.router.routes += [Route(path, endpoint) for path in ("/mcp", "/mcp/")]

    def connect():
        """Open a connection for one ``with`` block.

        It is not a FastAPI dependency on purpose. Those stay open until the whole
        request ends, so waiting requests could use up every shared connection.
        """
        return closing(open_database(database, create=False))

    def current_token(sent: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        """Return the caller's user ID and token, or answer 401."""
        user_id = None
        if sent:
            with connect() as db:
                user_id = accounts.authenticate(db, sent.credentials, now=clock())
        if user_id is None:
            raise HTTPException(401, UNAUTHORIZED,
                                headers={"WWW-Authenticate": "Bearer"})
        return user_id, sent.credentials

    Caller = Annotated[tuple, Depends(current_token)]

    def maybe_demo(sent: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        """Return the ID behind a bearer that came with a sign-up, or None. Only a demo user's ID has an effect."""
        with connect() as db:
            return accounts.authenticate(db, sent.credentials, now=clock()) if sent else None

    MaybeDemo = Annotated[int | None, Depends(maybe_demo)]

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
                    accounts.TooManyAttempts: 429, accounts.NoAccount: 404, amazon.AmazonError: 502}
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
    def eval_token(body: EvalProfile) -> Token:
        """Create a fresh evaluator user and return its bearer token."""
        profile = accounts.normalize_profile(**body.model_dump())
        with connect() as db:
            user_id = accounts.create_user(db, profile, now=clock())
            return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.get("/api/auth/options")
    def sign_in_options() -> SignInOptions:
        """Say whether Login with Amazon works here and how long a demo is."""
        return SignInOptions(amazon_client_id=amazon_keys[0] or None, demo_messages=demo_limit)

    @app.post("/api/auth/demo")
    def start_demo(body: ProfileInput) -> Token:
        """Create a demo user, who may send a few chat messages before signing up."""
        profile = accounts.normalize_profile(**body.model_dump())
        with connect() as db:
            return Token(token=accounts.issue_token(db, accounts.create_demo(db, profile, now=clock()), now=clock()))

    @app.post("/api/auth/amazon")
    def amazon_log_in(body: AmazonLogin, demo_id: MaybeDemo) -> Token:
        """Sign in with an Amazon account, or sign up. A demo user's bearer keeps the cart and chat."""
        if not all(amazon_keys):
            raise HTTPException(503, "Login with Amazon is not set up on this server")
        profile = accounts.normalize_profile(**body.profile.model_dump()) if body.profile else None
        found = amazon.account_id(body.code, body.verifier, body.return_address, *amazon_keys)
        with connect() as db:
            user_id = accounts.amazon_user(db, found, profile, now=clock(), demo_id=demo_id)
            return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.post("/api/auth/signup", status_code=201)
    def sign_up(body: SignUp, demo_id: MaybeDemo) -> Token:
        """Register a user with a profile. A demo user's bearer keeps the cart and chat."""
        profile = accounts.normalize_profile(**body.profile.model_dump())
        with connect() as db:
            user_id = accounts.create_user(db, profile, email=body.email, password=body.password,
                                           now=clock(), demo_id=demo_id)
            return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.post("/api/auth/login")
    def log_in(body: Login) -> Token:
        """Exchange an email and password for a new bearer token."""
        with connect() as db:
            user_id = accounts.log_in(db, body.email, body.password, now=clock())
            return Token(token=accounts.issue_token(db, user_id, now=clock()))

    @app.post("/api/auth/logout", status_code=204)
    def log_out(caller: Caller) -> None:
        """Revoke the bearer token used for this request."""
        with connect() as db:
            accounts.revoke_token(db, caller[1])

    @app.get("/api/profile")
    def read_profile(caller: Caller) -> DemoProfile | Profile:
        """Return the caller's own profile, and for a demo user how many chat messages are left."""
        with connect() as db:
            stored = accounts.get_profile(db, caller[0])
            used = accounts.demo_messages(db, caller[0]) if demo_limit else None
        if used is None:
            return Profile(**stored)
        return DemoProfile(**stored, demo_messages_left=max(0, demo_limit - used))

    @app.put("/api/profile")
    def update_profile(body: ProfileInput, caller: Caller) -> Profile:
        """Replace the caller's whole profile and return the stored result."""
        with connect() as db:
            accounts.replace_profile(db, caller[0], accounts.normalize_profile(**body.model_dump()))
            return Profile(**accounts.get_profile(db, caller[0]))

    talking = weakref.WeakValueDictionary()

    def saved_chat(user_id):
        """Read a conversation with its own connection."""
        with connect() as db:
            return genie.load_chat(db, user_id)

    def store_chat(user_id, turn, state):
        """Save a conversation with its own connection."""
        with connect() as db:
            return genie.save_chat(db, user_id, turn, state)

    def count_chat(user_id, waiting):
        """Count a message with its own connection."""
        with connect() as db:
            return genie.count_message(db, user_id, clock(), *limits, waiting=waiting)

    def count_demo(user_id, add):
        """Read or raise the number of a demo user's messages with its own connection."""
        with connect() as db:
            return accounts.demo_messages(db, user_id, add=add)

    def recall(user_id, arguments):
        """Look up past orders for Genie, or explain why the arguments are wrong."""
        try:
            wanted = PastOrders.model_validate(arguments)
            with connect() as db:
                return True, memory.past_orders(db, user_id, restaurant_name=wanted.restaurant_name,
                                                diet=wanted.diet, allergens=wanted.exclude_allergens)
        except ValidationError as error:
            return False, "; ".join(".".join(map(str, item["loc"])) + ": " + item["msg"] for item in error.errors())
        except (accounts.AccountError, search.SearchError) as error:
            return False, str(error)

    def available(name):
        """Say if a model can answer now, as far as this server knows."""
        return clock() >= resting.get(name, 0)

    def watched(name):
        """Wrap a model so that the server remembers when its service reports a limit."""
        async def ask(*request):
            """Pass one request on."""
            try:
                answer = await models[name](*request)
            except genie.ModelError as error:
                if error.limited:
                    resting[name] = clock() + min(REST_SECONDS if error.wait is None else error.wait, 86400)
                raise
            resting.pop(name, None)
            return answer
        ask.streams = getattr(models[name], "streams", False)
        return ask

    async def answer_chat(body, caller, tell=None):
        """Finish one turn, or refuse it before anything happens."""
        user_id, token = caller
        if not models:
            raise HTTPException(503, "Genie has no AI model. Set GENIE_MODEL and the key it needs, and restart")
        # Without a choice, the first model that can answer now is used.
        chosen = next(filter(available, models), next(iter(models))) if body.model is None else body.model
        if chosen not in models:
            raise HTTPException(422, "That AI model is not offered here. Choose another one")
        lock = talking.setdefault(user_id, asyncio.Lock())
        async with lock:
            turn, state = await run_in_threadpool(saved_chat, user_id)
            if state["last"] and body.turn == turn - 1 and body.text == state["last"]["text"]:
                return ChatAnswer(turn=turn, **state["last"]["answer"])
            if body.turn != turn:
                raise HTTPException(409, "This chat has moved on. Read it again before you answer")
            demo = await run_in_threadpool(count_demo, user_id, 0) if demo_limit else None
            if demo is not None and demo >= demo_limit:
                raise HTTPException(403, f"Your demo of {demo_limit} messages has ended. Create a free account to go on. "
                                         "You keep your cart and this chat")
            # Neither a yes to a shown order nor a tap on Review order needs the model.
            simple = bool(state["pending"] or body.action)
            if not available(chosen) and not simple:
                # Refused before it counts.
                raise HTTPException(503, genie.UNAVAILABLE)
            if any(limits) and not await run_in_threadpool(count_chat, user_id, simple):
                raise HTTPException(429, "Genie has answered enough messages for today. Please come back tomorrow. "
                                         "Your cart and orders are safe")
            # Genie is an ordinary MCP client. It uses the public endpoint with the user's own token.
            async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), timeout=30,
                                          headers={"Authorization": f"Bearer {token}"}) as http:
                async with Client(streamable_http_client("http://127.0.0.1/mcp", http_client=http)) as client:
                    async def call(tool, arguments):
                        """Call one tool and separate refusals from results."""
                        if tool == MEMORY_TOOL["name"]:
                            return await run_in_threadpool(recall, user_id, arguments)
                        try:
                            result = await client.call_tool(tool, arguments)
                        except MCPError as error:
                            return False, str(error)
                        if result.is_error:
                            return False, result.content[0].text.removeprefix(f"Error executing tool {tool}: ")
                        return True, result.structured_content
                    tools = [{"name": tool.name, "description": tool.description, "parameters": tool.input_schema}
                             for tool in (await client.list_tools()).tools] + [MEMORY_TOOL]
                    answer = await genie.take_turn(call, tools, watched(chosen), state, body.text, tell, body.action)
            if not await run_in_threadpool(store_chat, user_id, turn, state):
                raise HTTPException(409, "This chat has moved on. Read it again before you answer")
            if demo is not None and answer["kind"] != "error" and body.action is None:
                await run_in_threadpool(count_demo, user_id, 1)
            return ChatAnswer(turn=turn + 1, **answer)

    @app.get("/api/models")
    def list_models(caller: Caller) -> list[ModelChoice]:
        """List the AI models that Genie can use here, the default first, and which can answer now."""
        return [ModelChoice(id=name, name=model.model_name(name), available=available(name)) for name in models]

    @app.post("/api/chat")
    async def chat(body: ChatMessage, caller: Caller) -> ChatAnswer:
        """Send one message to Genie. Repeating a message returns the same answer."""
        return await answer_chat(body, caller)

    @app.post("/api/chat/stream", response_class=StreamingResponse, responses={200: {
        "content": {"text/event-stream": {}}, "description": "Events: step, text, reset, then one done or failed."}})
    async def stream_chat(body: ChatMessage, caller: Caller):
        """Send one message and watch Genie work. Repeating a message follows the same turn from its start."""
        key = (caller[0], body.turn, body.text)
        turn = live.get(key)
        if turn is None:
            turn = live[key] = LiveTurn()
            task = asyncio.create_task(turn.work(answer_chat(body, caller, turn.tell)))
            working.add(task)
            task.add_done_callback(lambda task: (working.discard(task), live.pop(key, None)))
        await turn.started()
        # Some proxies would otherwise hold the events back until the end.
        return StreamingResponse(turn.follow(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.get("/api/orders/{order_id}/stream", response_class=StreamingResponse, responses={
        200: {"content": {"text/event-stream": {}}, "description": "Events: status, or stopped when the token ends."},
        204: {"description": "The viewer has already seen the last status."},
        404: {"description": "The caller has no such order."}})
    async def stream_order(order_id: Annotated[str, Path(
            max_length=20, pattern="^[A-Za-z0-9-]+$", description="An order ID, or 'latest'.")],
                           caller: Caller, last_event_id: Annotated[str | None, Header()] = None):
        """Follow one of the caller's orders. Last-Event-ID skips what was already seen."""
        user_id, token = caller

        def look(order_id):
            """Read the order with its own connection, but only while the token is current."""
            with connect() as db:
                now = clock()
                if accounts.authenticate(db, token, now=now) != user_id:
                    return None
                return orders.order_progress(db, user_id, order_id, now=now)
        try:
            view = await run_in_threadpool(look, None if order_id.lower() == "latest" else order_id)
        except orders.OrderError as error:
            raise HTTPException(404, str(error)) from None
        if view is None:
            raise HTTPException(401, UNAUTHORIZED, headers={"WWW-Authenticate": "Bearer"})
        # An ID from another order counts as nothing seen.
        known = re.fullmatch(re.escape(view["order_id"]) + r":([0-9]{1,2})", last_event_id or "")
        seen = int(known[1]) if known else -1
        if view["final"] and seen >= view["steps"][-1]["number"]:
            return Response(status_code=204)
        return StreamingResponse(follow_order(view, seen, look, app.state.stopping), media_type="text/event-stream",
                                 headers={"X-Accel-Buffering": "no"})

    @app.get("/api/chat")
    def read_chat(caller: Caller) -> ChatHistory:
        """Return the caller's recent conversation."""
        with connect() as db:
            turn, state = genie.load_chat(db, caller[0])
        lines = [ChatLine(role=said["role"], text=said["content"], dishes=said.get("dishes", []))
                 for spoken in state["turns"] for said in (spoken[0], spoken[-1])]
        last = ChatAnswer(turn=turn, **state["last"]["answer"]) if state["last"] else None
        return ChatHistory(turn=turn, lines=lines, last=last)

    @app.delete("/api/chat", status_code=204)
    def forget_chat(caller: Caller) -> None:
        """Forget the caller's conversation. The cart and orders stay."""
        with connect() as db, transaction(db):
            db.execute("DELETE FROM chats WHERE user_id = ?", (caller[0],))

    return app
