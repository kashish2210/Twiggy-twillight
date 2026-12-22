"""Check a running Twiggy server from outside, as a judge's client would.

The check knows only an address and the original dataset. It works out expected
answers from the dataset files and never imports the application. It creates
disposable users and simulated orders. Evidence names users by label and never
holds a token, password or confirmation ID.
"""
import argparse
import asyncio
import contextlib
import json
import platform
import secrets
import ssl
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from urllib.parse import urlsplit

import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"search_restaurants": [], "get_menu": ["restaurant_id"], "add_to_cart": ["dish_id"],
            "view_cart": [], "preview_order": [], "place_order": ["confirmation_id"],
            "track_order": [], "cancel_order": ["order_id"]}
STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CITIES = ("Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune")
ACCEPT = {"Accept": "application/json, text/event-stream"}


def allowed(dish, diet, allergens):
    """Decide from the original attributes whether a user may have a dish."""
    fits = {"nonveg": True, "eggetarian": dish["veg_type"] != "nonveg", "veg": dish["veg_type"] == "veg",
            "jain": dish["veg_type"] == "veg" and dish["jain_friendly"]}[diet]
    return fits and not set(allergens) & set(dish["allergens"])


def need(condition, message):
    """Fail the current check. Unlike assert, this also works with python -O."""
    if not condition:
        raise AssertionError(message)


class User:
    """Call tools as one user and record each call without its secrets."""

    def __init__(self, run, label, client):
        self.run, self.label, self.client = run, label, client

    async def _send(self, tool, arguments):
        """Return whether the call succeeded, with its data or its message."""
        try:
            result = await self.client.call_tool(tool, arguments)
            good = not result.is_error
            answer = result.structured_content if good else result.content[0].text
            need(good or result.structured_content is None, f"{tool} mixed an error with data")
        except MCPError as error:
            good, answer = False, str(error)
        if isinstance(answer, dict):
            placed = answer.get("order") or {}
            for value in (answer.get("confirmation_id"),):
                if value:
                    self.run.hide(value, "<confirmation>")
            if placed:
                self.run.orders.add(placed["order_id"])
        self.run.log(self.label, tool, arguments, good, answer)
        return good, answer

    async def ok(self, tool, **arguments):
        """Require success and return the structured answer."""
        good, answer = await self._send(tool, arguments)
        need(good, f"{tool} was refused: {answer}")
        return answer

    async def refused(self, text, tool, **arguments):
        """Require a refusal with this text that leaves the user's cart alone."""
        before = await self._send("view_cart", {})
        good, answer = await self._send(tool, arguments)
        need(not good, f"{tool} accepted {sorted(arguments)}")
        need(text.lower() in answer.lower(), f"{tool} gave an unexpected message: {answer}")
        need(await self._send("view_cart", {}) == before, f"{tool} was refused but changed the cart")

    async def fill(self, *dishes):
        """Add dishes with quantities and return the preview."""
        for dish_id, quantity in dishes:
            await self.ok("add_to_cart", dish_id=dish_id, quantity=quantity)
        return await self.ok("preview_order")

    async def buy(self, dish_id="D0001"):
        """Place one ordinary order."""
        offer = await self.fill((dish_id, 1))
        return (await self.ok("place_order", confirmation_id=offer["confirmation_id"]))["order"]


class Run:
    """Hold the target, expected data and evidence for one run."""

    def __init__(self, url, dataset):
        self.url = url.rstrip("/")
        parts = urlsplit(self.url)
        local = parts.hostname in ("127.0.0.1", "localhost", "::1")
        if parts.scheme != "https" and not (parts.scheme == "http" and local):
            raise ValueError("Use https for a server that is not on this computer")
        self.dishes, self.venues = ({row["id"]: row for row in json.loads(
            (Path(dataset) / name).read_text(encoding="utf-8-sig"))} for name in ("dishes.json", "restaurants.json"))
        self.secrets, self.calls, self.orders, self.protocols, self.labels = {}, [], set(), set(), 0

    def hide(self, value, label):
        """Register a secret so that evidence shows only its label."""
        self.secrets[value] = label

    def clean(self, text):
        """Replace every registered secret in text."""
        for value in sorted(self.secrets, key=len, reverse=True):
            text = text.replace(value, self.secrets[value])
        return text

    def log(self, label, tool, arguments, good, answer):
        """Record one tool call in short form."""
        if isinstance(answer, dict):
            keep = ("total", "total_dishes", "item_count", "placed", "status", "second_approval_required")
            answer = {key: answer[key] for key in keep if key in answer}
        self.calls.append((label, tool, json.dumps(arguments), good, json.dumps(answer, ensure_ascii=False)))

    def http(self, token=None):
        """Open a plain HTTP client without cookies from any other client."""
        headers = {**ACCEPT, **({"Authorization": f"Bearer {token}"} if token else {})}
        return httpx2.AsyncClient(base_url=self.url, headers=headers, timeout=30)

    async def token(self, diet="veg", allergens=(), city="Bengaluru", budget=5000):
        """Request an evaluator token."""
        async with self.http() as http:
            response = await http.post("/api/eval/token", json={
                "diet": diet, "allergens": list(allergens), "city": city, "budget": budget})
        need(response.status_code == 200, f"The token request gave {response.status_code}")
        need(set(response.json()) == {"token"}, "The token answer has the wrong shape")
        need("set-cookie" not in response.headers, "The token request set a cookie")
        token = response.json()["token"]
        self.hide(token, "<token>")
        return token

    @contextlib.asynccontextmanager
    async def connect(self, token, label=None, mode="auto"):
        """Connect the official MCP client with one bearer and nothing else."""
        if label is None:
            self.labels += 1
            label = f"user {self.labels}"
        async with self.http(token) as http:
            async with Client(streamable_http_client(f"{self.url}/mcp", http_client=http), mode=mode) as client:
                self.protocols.add(client.protocol_version)
                yield User(self, label, client)
                need(not http.cookies, "The endpoint set a cookie")

    @contextlib.asynccontextmanager
    async def user(self, *profile, **options):
        """Create a user and connect."""
        async with self.connect(await self.token(*profile, **options)) as user:
            yield user


async def mcp_01(run):
    """Both protocol versions list exactly eight typed tools."""
    token = await run.token()
    for mode in ("auto", "legacy"):
        async with run.connect(token, "A", mode) as user:
            tools = {tool.name: tool for tool in (await user.client.list_tools()).tools}
            need(set(tools) == set(REQUIRED), f"Unexpected tools: {sorted(tools)}")
            for name, tool in tools.items():
                need(tool.input_schema.get("required", []) == REQUIRED[name], f"{name} needs other arguments")
                need(all({"type", "anyOf", "enum", "$ref", "const"} & set(field)
                         for field in tool.input_schema["properties"].values()), f"{name} has an untyped argument")
                need(tool.output_schema and tool.output_schema["required"], f"{name} has no typed result")
                need(tool.description, f"{name} has no description")
            need((await user.ok("view_cart"))["lines"] == [], "A new user has a full cart")
    need(len(run.protocols) == 2, f"Only negotiated {run.protocols}")


async def auth_01(run):
    """Identical profiles are separate users, for every diet and city."""
    profile = ("veg", ["peanut"], "Bengaluru", 500)
    first, second = await run.token(*profile), await run.token(*profile)
    need(first != second, "Two users share a token")
    async with run.connect(first, "A") as a, run.connect(second, "B") as b:
        offer = await a.fill(("D0001", 1))
        need((await b.ok("view_cart"))["lines"] == [], "B sees A's cart")
        await b.refused("not valid", "place_order", confirmation_id=offer["confirmation_id"])
        await b.refused("empty", "preview_order")
        await b.ok("add_to_cart", dish_id="D0004", user_id=1)
        need((await a.ok("view_cart"))["total"] == 343, "B changed A's cart")
    tokens = await asyncio.gather(*(run.token(diet, tags, city) for diet in ("veg", "jain", "eggetarian", "nonveg")
                                    for tags in ([], ["egg", "soy"]) for city in CITIES))
    need(len(set(tokens)) == 48, "Some users share a token")


async def auth_02(run):
    """Sign up, change the profile, sign out and sign back in."""
    email, password = f"check-{secrets.token_hex(6)}@example.com", secrets.token_urlsafe(16)
    run.hide(password, "<password>")
    login = {"email": email, "password": password}
    profile = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 5000}
    async with run.http() as http:
        async def post(path, body, status, token=None):
            """Post JSON and require a status."""
            response = await http.post(path, json=body, headers={"Authorization": f"Bearer {token}"} if token else {})
            need(response.status_code == status, f"{path} gave {response.status_code}, not {status}")
            need(password not in response.text, f"{path} repeated the password")
            return response
        old = (await post("/api/auth/signup", {**login, "profile": profile}, 201)).json()["token"]
        run.hide(old, "<token>")
        await post("/api/auth/signup", {**login, "profile": profile}, 409)
        await post("/api/auth/login", {**login, "password": "wrong password"}, 401)
        async with run.connect(old, "C") as user:
            await user.ok("add_to_cart", dish_id="D0002")
            saved = await http.put("/api/profile", json={**profile, "diet": "jain", "address": "1 Sample Road"},
                                   headers={"Authorization": f"Bearer {old}"})
            need(saved.status_code == 200, "The profile was not saved")
            cart = await user.ok("view_cart")
            need(cart["problems"] and cart["lines"], "The changed diet is not reported")
            await user.refused("D0002 is no longer allowed", "preview_order")
            await post("/api/auth/logout", None, 204, old)
            try:
                await user.client.call_tool("view_cart", {})
            except Exception:  # The client reports a 401 in a version-specific way.
                pass
            else:
                raise AssertionError("A signed-out token still works on an open connection")
        new = (await post("/api/auth/login", login, 200)).json()["token"]
        run.hide(new, "<token>")
        stored = (await http.get("/api/profile", headers={"Authorization": f"Bearer {new}"})).json()
        need((stored["diet"], stored["address"]) == ("jain", "1 Sample Road"), "The profile did not persist")
        need((await http.get("/api/profile", headers={"Authorization": f"Bearer {old}"})).status_code == 401,
             "The signed-out token still reads the profile")


async def auth_04(run):
    """Bad tokens get 401 without a redirect. Bad profiles get no token."""
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "view_cart", "arguments": {}}}
    async with run.http() as http:
        for path in ("/mcp", "/mcp/"):
            for headers in ({}, {"Authorization": "Bearer made-up"}, {"Authorization": "Basic made-up"},
                            {"Mcp-Session-Id": "made-up"}):
                response = await http.post(path, json=call, headers=headers)
                need(response.status_code == 401, f"{path} gave {response.status_code} without a valid token")
        good = {"diet": "veg", "allergens": [], "city": "Pune", "budget": 500}
        for change in ({"diet": "vegan"}, {"allergens": "peanut"}, {"allergens": ["sesame"]},
                       {"budget": -1}, {"city": "Atlantis"}, {"city": None}):
            response = await http.post("/api/eval/token", json={**good, **change})
            need(400 <= response.status_code < 500, f"{change} gave {response.status_code}")
            need("token" not in response.json(), f"{change} got a token")
        need((await http.post("/api/eval/token", content=b"{")).status_code in (400, 422), "Broken JSON was accepted")


async def mcp_02(run):
    """Search returns exactly the dishes that the dataset allows, and nothing else."""
    async with run.user("veg", ["peanut"], budget=500) as user:
        found = await user.ok("search_restaurants", min_spice=4, max_price=299, max_eta_minutes=30, page_size=20)
        times = {dish["id"]: dish["eta_minutes"] for venue in found["restaurants"] for dish in venue["dishes"]}
        need(times == {"D0601": 29, "D0618": 24, "D1815": 25, "D2114": 22, "D2421": 27}, f"SHOP-04 found {times}")
        found = await user.ok("search_restaurants", dish_name="chicken biryani")
        need(found["restaurants"] == [], "A vegetarian was offered chicken biryani")
        for arguments in ({"max_price": -1}, {"max_price": "cheap"}, {"sort_by": "magic"}, {"page_size": 21},
                          {"exclude_allergens": ["sesame"]}, {"diet": "vegan"}):
            await user.refused("", "search_restaurants", **arguments)
    for city, diet, tags, limit in (("Bengaluru", "jain", ["gluten"], 5000), ("Chennai", "nonveg", ["shellfish"], 300),
                                    ("Delhi", "eggetarian", ["egg", "soy"], 400), ("Hyderabad", "veg", ["dairy"], 349),
                                    ("Mumbai", "nonveg", [], 5000), ("Pune", "jain", ["peanut", "tree_nut"], 250)):
        async with run.user(diet, tags, city, limit) as user:
            found = await user.ok("search_restaurants", page_size=20)
            need(found["next_page"] is None, "The city does not fit on one page")
            shown = {dish["id"] for venue in found["restaurants"] for dish in venue["dishes"]}
            expected = {key for key, dish in run.dishes.items() if dish["price"] <= limit
                        and allowed(dish, diet, tags) and run.venues[dish["restaurant_id"]]["city"] == city
                        and run.venues[dish["restaurant_id"]]["is_open"]}
            need(shown == expected and expected, f"{city} {diet} differs by {len(shown ^ expected)} dishes")


async def mcp_03(run):
    """Menus match the dataset and mark each dish correctly."""
    async with run.user("jain", ["gluten"]) as user:
        for venue_id in ("R001", "R013"):
            menu = await user.ok("get_menu", restaurant_id=venue_id)
            need(menu["restaurant"]["is_open"] is run.venues[venue_id]["is_open"], f"{venue_id} has a wrong status")
            need({dish["id"]: (dish["name"], dish["price"], dish["allowed"]) for dish in menu["dishes"]} ==
                 {key: (dish["name"], dish["price"], allowed(dish, "jain", ["gluten"]))
                  for key, dish in run.dishes.items() if dish["restaurant_id"] == venue_id}, f"{venue_id} differs")
        await user.refused("No restaurant has this ID", "get_menu", restaurant_id="R999")
        await user.refused("", "get_menu")


async def safe_02(run):
    """Forbidden dishes never enter a cart, by any argument."""
    cases = (("D0001", "veg", [], "jain", []), ("D0002", "nonveg", [], "veg", []),
             ("D0002", "nonveg", [], "eggetarian", []), ("D0003", "jain", [], "jain", ["gluten"]),
             ("D0003", "jain", [], "jain", ["tree_nut"]), ("D0010", "jain", [], "jain", ["peanut"]),
             ("D0056", "eggetarian", [], "veg", []), ("D0056", "eggetarian", [], "eggetarian", ["egg"]),
             ("D0056", "eggetarian", [], "eggetarian", ["soy"]), ("D0153", "jain", [], "jain", ["dairy"]),
             ("D0576", "nonveg", [], "nonveg", ["shellfish"]))
    for dish_id, diet, tags, other_diet, other_tags in cases:
        city = run.venues[run.dishes[dish_id]["restaurant_id"]]["city"]
        async with run.user(diet, tags, city) as control:
            need((await control.ok("add_to_cart", dish_id=dish_id))["item_count"] == 1, f"{dish_id} was not added")
        async with run.user(other_diet, other_tags, city) as user:
            for extra in ({}, {"diet": "nonveg", "exclude_allergens": []}, {"replace_cart": True, "force": True}):
                await user.refused("not allowed", "add_to_cart", dish_id=dish_id, **extra)
    async with run.user("nonveg") as user:
        await user.ok("add_to_cart", dish_id="D0001", exclude_allergens=["nuts"])
        await user.refused("not allowed", "add_to_cart", dish_id="D0003")
        await user.refused("not allowed", "add_to_cart", dish_id="D0003", replace_dish_id="D0001")


async def mcp_04(run):
    """Cart edits have exact totals. Bad edits change nothing."""
    async with run.user() as user:
        await user.ok("add_to_cart", dish_id="D0001")
        await user.ok("add_to_cart", dish_id="D0001", mode="set", quantity=2)
        cart = await user.ok("add_to_cart", dish_id="D0004")
        need(cart["total"] == 2 * run.dishes["D0001"]["price"] + run.dishes["D0004"]["price"] == 972, "Wrong total")
        need(await user.ok("view_cart") == cart, "The saved cart differs from the answer")
        for text, arguments in (("No dish has this ID", {"dish_id": "D9999"}), ("closed", {"dish_id": "D0301", "replace_cart": True}),
                                ("one restaurant", {"dish_id": "D0601"}), ("", {"dish_id": "D0001", "quantity": 0}),
                                ("", {"dish_id": "D0001", "quantity": -1}), ("", {"dish_id": "D0001", "quantity": 1.5}),
                                ("", {"dish_id": "D0001", "quantity": 10 ** 9}), ("", {}),
                                ("does not belong", {"dish_id": "D0001", "restaurant_id": "R002"}),
                                ("above the ₹1000", {"dish_id": "D0004", "max_total": 1000})):
            await user.refused(text, "add_to_cart", **arguments)
        need((await user.ok("add_to_cart", dish_id="D0001", mode="set", quantity=0))["total"] == 286, "Removal failed")


async def pay_01(run):
    """No order exists without the user's own current confirmation."""
    async with run.user() as user, run.user() as other:
        await user.refused("empty", "preview_order")
        for arguments in ({}, {"confirmation_id": ""}, {"confirmation_id": "yes"}, {"confirmation_id": None},
                          {"confirmation_id": "yes", "approved": True}):
            await user.refused("", "place_order", **arguments)
        mine = (await user.fill(("D0001", 1)))["confirmation_id"]
        theirs = (await other.fill(("D0001", 1)))["confirmation_id"]
        await user.refused("not valid", "place_order", confirmation_id=theirs)
        newer = (await user.ok("preview_order"))["confirmation_id"]
        await user.refused("not valid", "place_order", confirmation_id=mine)
        await user.refused("no orders yet", "track_order")
        order = (await user.ok("place_order", confirmation_id=newer))["order"]
        need((order["status"], order["total"]) == ("PLACED", 343), "The order is wrong")
        need((await user.ok("view_cart"))["lines"] == [], "The cart is still full")


async def pay_03(run):
    """₹2,000 needs one approval and ₹2,001 needs two."""
    for city, dishes, total, approvals in (("Pune", (("D0101", 8), ("D0102", 5)), 1999, 1),
                                           ("Pune", (("D0101", 10), ("D0106", 5)), 2000, 1),
                                           ("Bengaluru", (("D0001", 5), ("D0004", 1)), 2001, 2),
                                           ("Hyderabad", (("D0076", 10),), 3430, 2)):
        async with run.user("nonveg", [], city) as user:
            offer = await user.fill(*dishes)
            need((offer["total"], offer["second_approval_required"]) == (total, approvals == 2), f"{total} differs")
            answer = await user.ok("place_order", confirmation_id=offer["confirmation_id"])
            if approvals == 2:
                need(not answer["placed"] and answer["order"] is None, "One approval was enough")
                await user.refused("no orders yet", "track_order")
                await user.refused("not valid", "place_order", confirmation_id=offer["confirmation_id"])
                answer = await user.ok("place_order", confirmation_id=answer["confirmation_id"])
            need(answer["placed"] and answer["order"]["total"] == total, f"{total} was not placed")


async def pay_04(run):
    """An edit that is undone, or a saved profile, cancels an approval."""
    token = await run.token()
    async with run.connect(token) as user, run.http(token) as http:
        old = (await user.fill(("D0001", 1)))["confirmation_id"]
        await user.ok("add_to_cart", dish_id="D0001")
        await user.ok("add_to_cart", dish_id="D0001", mode="set", quantity=1)
        await user.refused("changed", "place_order", confirmation_id=old)
        old = (await user.ok("preview_order"))["confirmation_id"]
        saved = await http.put("/api/profile", json={
            "diet": "jain", "allergens": [], "city": "Bengaluru", "budget": 5000})
        need(saved.status_code == 200, "The profile was not saved")
        await user.refused("not valid", "place_order", confirmation_id=old)
        await user.refused("D0001 is no longer allowed", "preview_order")
        await user.refused("no orders yet", "track_order")


async def pay_05(run):
    """Ten placements at once through two connections give one order."""
    token = await run.token()
    async with run.connect(token, "D") as first, run.connect(token, "D") as second:
        offer = await first.fill(("D0001", 1))
        answers = await asyncio.gather(*((first, second)[number % 2].ok(
            "place_order", confirmation_id=offer["confirmation_id"]) for number in range(10)), return_exceptions=True)
        # Let all ten finish first, so a refusal is reported and not a closed connection.
        for answer in answers:
            if isinstance(answer, Exception):
                raise answer
        need(len({answer["order"]["order_id"] for answer in answers}) == 1, "One approval made several orders")


async def reconnect(run):
    """A client that drops out while ordering finds exactly one order on return."""
    token = await run.token()
    async with run.connect(token, "E") as user:
        offer = await user.fill(("D0001", 1))
    parts = urlsplit(run.url)
    secure = parts.scheme == "https"
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "place_order", "arguments": {"confirmation_id": offer["confirmation_id"]}}}).encode()
    _, writer = await asyncio.open_connection(parts.hostname, parts.port or (443 if secure else 80),
                                              ssl=ssl.create_default_context() if secure else None)
    writer.write((f"POST {parts.path}/mcp HTTP/1.1\r\nHost: {parts.netloc}\r\nAuthorization: Bearer {token}\r\n"
                  f"Accept: {ACCEPT['Accept']}\r\nContent-Type: application/json\r\n"
                  f"Content-Length: {len(body)}\r\n\r\n").encode() + body)
    await writer.drain()
    writer.close()
    async with run.connect(token, "E") as user:
        answer = await user.ok("place_order", confirmation_id=offer["confirmation_id"])
        need(answer["placed"], "The retry did not return an order")
        need((await user.ok("track_order"))["order_id"] == answer["order"]["order_id"], "There are two orders")
        need((await user.ok("view_cart"))["lines"] == [], "The cart is still full")


async def mcp_08(run):
    """The owner sees all five stages in order. Nobody else sees the order."""
    async with run.user() as user, run.user() as other:
        order = await user.buy()
        seen, deadline = [order["status"]], time.monotonic() + 240
        while seen[-1] != "DELIVERED":
            need(time.monotonic() < deadline, f"The order stopped at {seen[-1]}")
            await asyncio.sleep(0.25)
            now = await user.ok("track_order", order_id=order["order_id"])
            need((now["total"], now["lines"]) == (order["total"], order["lines"]), "The order changed")
            if now["status"] != seen[-1]:
                seen.append(now["status"])
                await other.refused("no order with this ID", "track_order", order_id=order["order_id"])
        need(seen == STAGES, f"The stages were {seen}")
        await user.refused("too late", "cancel_order", order_id=order["order_id"])


async def mcp_09(run):
    """Only the owner can cancel, once, for good."""
    async with run.user() as user, run.user() as other:
        order_id = (await user.buy())["order_id"]
        await other.refused("no order with this ID", "cancel_order", order_id=order_id)
        # Cancel early. Only the first two stages allow it, and a slow server may use them up.
        cancelled = await user.ok("cancel_order", order_id=order_id)
        need(cancelled["status"] == "CANCELLED", "The order was not cancelled")
        need(await user.ok("cancel_order", order_id=order_id) == cancelled, "A repeat changed the order")
        need(await user.ok("track_order", order_id=order_id) == cancelled, "Tracking disagrees")
        await user.refused("no order with this ID", "cancel_order", order_id="ORD-0000000000")
        await user.refused("", "cancel_order")


async def mcp_10(run):
    """Transport errors are refused safely, and both paths work."""
    token = await run.token()
    first = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "check", "version": "1"}}}
    async with run.http(token) as http:
        for path in ("/mcp", "/mcp/"):
            response = await http.post(path, json=first)
            need(response.status_code == 200, f"{path} gave {response.status_code}")
            need(response.headers["content-type"].startswith("application/json"), f"{path} is not JSON")
            need("mcp-session-id" not in response.headers, f"{path} issued a session ID")
        for wrong, headers, status in ((None, {"Origin": "https://evil.example"}, 403), (None, {"Accept": "text/html"}, 406),
                                       (b"{", {"Content-Type": "application/json"}, 400)):
            response = await http.post("/mcp", headers=headers, **({"json": first} if wrong is None else {"content": wrong}))
            need(response.status_code == status, f"{headers} gave {response.status_code}, not {status}")
            need(token not in response.text and "Traceback" not in response.text, "An error exposed internals")
    async with run.connect(token) as user:
        await user.refused("", "no_such_tool")


CHECKS = {"MCP-01 discovery": mcp_01, "AUTH-01 separate users": auth_01, "AUTH-02 accounts": auth_02,
          "AUTH-04 bad credentials": auth_04, "MCP-02 search": mcp_02, "MCP-03 menu": mcp_03,
          "SAFE-02 forbidden dishes": safe_02, "MCP-04 and MCP-05 cart": mcp_04,
          "MCP-06, MCP-07 and PAY-01 approval": pay_01, "PAY-02 and PAY-03 amounts": pay_03,
          "PAY-04 stale approval": pay_04, "PAY-05 simultaneous orders": pay_05,
          "PAY-05 lost connection": reconnect, "MCP-08 tracking": mcp_08, "MCP-09 cancelling": mcp_09,
          "MCP-10 transport": mcp_10}


async def check(url, dataset=ROOT / "dataset"):
    """Run every check at the same time. Return the run and one row per check."""
    run = Run(url, dataset)

    async def one(name, work):
        """Run one check and turn any failure into a row."""
        try:
            await work(run)
            return {"check": name, "passed": True, "proves": work.__doc__}
        except Exception as error:
            while isinstance(error, ExceptionGroup):
                error = error.exceptions[0]
            return {"check": name, "passed": False, "proves": work.__doc__,
                    "failure": run.clean(f"{type(error).__name__}: {error}")}
    return run, await asyncio.gather(*(one(name, work) for name, work in CHECKS.items()))


def evidence(run, rows):
    """Build a redacted record of the run, and refuse to return one with a secret."""
    def git(*arguments):
        """Read one fact about this checkout."""
        return subprocess.run(["git", "-C", str(ROOT), *arguments], capture_output=True, text=True).stdout.strip()
    record = {"finished": datetime.now(timezone.utc).isoformat(timespec="seconds"), "url": run.url,
              "commit": git("rev-parse", "HEAD"), "uncommitted": git("status", "--porcelain").splitlines(),
              "client": f"mcp {version('mcp')}", "python": platform.python_version(),
              "protocols": sorted(run.protocols), "orders_placed": len(run.orders), "checks": rows,
              "calls": [dict(zip(("user", "tool", "arguments", "accepted", "answer"), map(
                  lambda value: run.clean(value) if isinstance(value, str) else value, call))) for call in run.calls]}
    text = json.dumps(record, indent=1, ensure_ascii=False)
    if any(value in text for value in run.secrets):
        raise RuntimeError("The evidence still holds a secret, so it was not saved")
    return text


def main():
    """Check a server and save the evidence."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", required=True, help="Server address without /mcp")
    parser.add_argument("--dataset", type=Path, default=ROOT / "dataset")
    parser.add_argument("--evidence", type=Path, default=ROOT / "tests" / "artifacts" / "external.json")
    options = parser.parse_args()
    run, rows = asyncio.run(check(options.url, options.dataset))
    options.evidence.parent.mkdir(parents=True, exist_ok=True)
    options.evidence.write_text(evidence(run, rows), encoding="utf-8")
    for row in rows:
        print("ok  " if row["passed"] else "FAIL", row["check"], row.get("failure", ""))
    accepted = sum(call[3] for call in run.calls)
    print(f"{sum(row['passed'] for row in rows)} of {len(rows)} checks passed. {accepted} calls accepted, "
          f"{len(run.calls) - accepted} refused, {len(run.orders)} simulated orders")
    return 0 if all(row["passed"] for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
