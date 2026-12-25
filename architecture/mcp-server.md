# One door for every assistant

MCP, the Model Context Protocol, is a common plug between AI assistants and other software. Twiggy publishes its ordering tools at one address, and an assistant that speaks MCP can use them without special code.

The interesting decision is who else uses that address: **Genie does, too.** Twiggy's own assistant enters through the same door as everyone else.

```mermaid
flowchart TB
    genie["Genie"]
    buttons["Buttons in the web app"]
    claude["Claude Code or<br/>your own client"]

    subgraph door["/mcp"]
        direction TB
        token{"Valid token?"}
        size["Under 64 KB, and from<br/>an allowed web page"]
        schema["Do the arguments match<br/>the tool's schema?"]
        token -->|yes| size --> schema
    end

    genie --> token
    buttons --> token
    claude --> token
    token -->|no| stop["401"]

    schema --> look["<b>Look</b><br/>search_restaurants<br/>get_menu<br/>view_cart<br/>track_order"]
    schema --> prepare["<b>Prepare</b><br/>add_to_cart<br/>preview_order"]
    schema --> commit["<b>Commit</b><br/>place_order<br/>cancel_order"]

    look --> rules["The same rules<br/>and the same database"]
    prepare --> rules
    commit --> rules

    classDef key fill:#ffad65,stroke:#8a4b12,color:#1c1c1f
    classDef no fill:#5a2326,stroke:#e06c75,color:#ffffff
    class rules key
    class stop no
```

If Genie had its own path to the cart, every safety rule would exist twice, and one copy would sooner or later be wrong. It also keeps us honest: if a tool is confusing for outside assistants, our own one suffers first.

## The eight tools

| Tool | What it does | What makes it careful |
|---|---|---|
| `search_restaurants` | Finds dishes by cuisine, name, price, rating, spice, time and diet | Every filter must match the same dish. Closed places are listed separately |
| `get_menu` | Lists a whole menu | Each dish says `allowed`, or which rule blocks it |
| `add_to_cart` | Adds, changes, swaps or removes a dish | A refused change alters nothing |
| `view_cart` | Shows the cart at today's prices | Separates *problems*, which stop an order, from *notices*, which need a yes |
| `preview_order` | Shows the exact order and gives a confirmation ID | Orders nothing |
| `place_order` | Places that order | Needs the ID. Repeating it never orders twice |
| `track_order` | Shows the current stage | The newest order if no ID is given |
| `cancel_order` | Cancels before the kitchen starts | Only the person's own orders |

## Made for a machine to read

A person can guess what a button means. An assistant only has the description, so the descriptions do real work:

- **Typed input and output.** Each tool publishes a schema for both directions, so a client can check them.
- **Hints about danger.** Each tool says whether it only reads, may destroy something, or is safe to repeat. A client can use this to decide when to ask its user.
- **Traps explained where they happen.** The price field itself says that "under 250" means 249. The spice field says that spicy means 4.
- **Refusals that help.** "Demo Kitchen (R3) is closed" lets an assistant recover. "Error 400" does not.
- **Limits in the answer.** A search reports which diet, allergens and price limit it applied, so the assistant can say so.

## Who are you?

The user comes from the token on the request, never from an argument. There is no `user_id` field to change, so an assistant cannot ask for somebody else's cart. Another person's order ID gives the same answer as one that does not exist.

The token is checked on **every** request. If it is signed out in the middle of a conversation, the next call fails.

The server keeps no session. Nothing is lost when it restarts, and no session ID exists that could be stolen.

## Try it

[The README](../README.md#connect-your-own-ai-assistant) shows how to get a token and connect a client. [The MCP guide](../docs/mcp.rst) lists every feature.

The outside check behaves like a stranger's client. It knows only the address and the original menu files, and tests the tools, the separation of users, the approvals and lost connections:

```console
uv run python -m tests.external_check --url http://127.0.0.1:8000
```

## What is missing

Tokens come from Twiggy itself. There is no OAuth sign-in for MCP, so an assistant that offers only an OAuth button cannot connect. The challenge asks for a token per user, so this is a choice and not an accident.

---

**In the code:** [`mcp_server.py`](../twiggy/mcp_server.py) defines the tools. The door itself is `BearerOnly` in [`api.py`](../twiggy/api.py).
