# [Twiggy Genie](https://15-207-133-118.sslip.io/)

**Order food by talking to an AI, without letting the AI make the dangerous decisions.**

Say "something spicy under ₹300, no peanuts, I'm vegetarian" to Genie or another assistant that can use MCP tools. Both use the same ordering rules. Genie asks for your approval before placing an order. Other MCP clients must ask you before using the confirmation ID.

## Visit

| Deployed on | Visit | What it is |
|---|---|---|
| Amazon Lightsail | **[15-207-133-118.sslip.io](https://15-207-133-118.sslip.io)** | The app. Choose **Try demo**, no account needed |
| AWS Amplify | **[twiggy-docs.amplify.app](https://twiggy-docs.amplify.app/)** | The manual |
| AWS Amplify | [Project introduction](https://twiggy-genie-5jj5kf.amplify.app/) | Optional static walkthrough |
| Amazon Lightsail | `https://15-207-133-118.sslip.io/mcp` | The MCP server, for AI assistants |
| GitHub | [kashish2210/Twiggy-twillight](https://github.com/kashish2210/Twiggy-twillight) | This code |

Orders are simulated. No restaurant is contacted and no money moves.

## For judges

Use **`https://15-207-133-118.sslip.io`** as the base URL for automated tests. Both endpoints run on Lightsail. You can test the tools without signing in to the web app or supplying an AI provider key.

1. **Create a test user.** Send a JSON profile to `POST /api/eval/token`. Each request creates a fresh user with a separate cart and order history.

   ```sh
   curl -fsS https://15-207-133-118.sslip.io/api/eval/token \
     -H 'Content-Type: application/json' \
     -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
   ```

   The response is `{"token":"..."}`. Keep the same token throughout one ordering task. Request a new one for each independent test.

2. **Connect MCP Inspector or your test client.** Choose **Streamable HTTP**, set the URL to `https://15-207-133-118.sslip.io/mcp` and send `Authorization: Bearer <token>` on every request. Replace `<token>` with the returned value.

3. **Verify the connection.** List tools to see [all eight MCP tools](#mcp-features). Call `view_cart` with `{}` and expect an empty cart for a fresh user. With the sample profile, `add_to_cart` with `{"dish_id":"D0010"}` should refuse the peanut-containing dish and leave the cart empty.

4. **Test checkout.** Add an eligible dish, call `preview_order` and review the total. After approval, pass the returned `confirmation_id` to `place_order`. Above ₹2,000, the first approval returns a second ID. Confirm again with that ID to place the order.

### Test logins

There is no shared password, because every tester gets a separate cart and order history.

| To test | Do this |
|---|---|
| MCP tools | Create a token with `POST /api/eval/token`, as in step 1 |
| The web app, quickly | Choose **Try demo**, review the city, diet and budget, then select **Start demo**. You get three chat messages without signing up |
| The web app, with an account | Choose **Sign in** → **Create account**. Use a unique test email at `example.com` and a new password. No email is sent |

The free-model deployment defaults to 100 chat messages a day across all users and 20 per account. The MCP tools and the **+** and **−** buttons do not count.

## Feature status

| Requirement | Status | Where to look |
|---|---|---|
| M1 Accounts and profile | Done | [Accounts](docs/accounts.rst) |
| M2 Commerce API and order simulator | Done | [Search](docs/discovery.rst), [cart](docs/cart.rst), [orders](docs/orders.rst) |
| M3 MCP server | Done. Tested with MCP Inspector and Claude Code | [MCP](docs/mcp.rst) |
| M4 Genie agent | Done | [Genie](docs/genie.rst) |
| M5 Guardrails in code | Done | [Diet and allergens](docs/eligibility.rst), [approval](docs/approval.rst), [untrusted text](docs/untrusted.rst) |
| M6 Evaluation | Done. All 40 sample requests | [Results](#evaluation) |
| G1 Streaming replies and visible tool calls | Done | [Web app](docs/web.rst) |
| G2 Memory of past orders | Done | [Genie](docs/genie.rst) |
| G3 Live order tracking | Done | [Tracking](docs/tracking.rst) |
| Bonus: Hinglish | Works in chat. Right after messages in Hindi letters, the answer may also use Hindi letters | [Genie](docs/genie.rst) |
| Bonus: voice, group orders, suggestions by time or weather | Not built | |

Restaurants, payments and deliveries are simulated.

## How it works

```mermaid
flowchart TB
    you([You])
    web["<b>Twiggy web app</b><br/>chat, photos, cart"]
    other["<b>Your own AI assistant</b><br/>for example Claude Code"]
    genie["<b>Genie</b><br/>understands your words"]
    ai["AI model<br/>suggests the next step"]
    mcp{{"<b>MCP server</b><br/>8 ordering tools"}}
    rules["<b>Safety rules in code</b><br/>diet, allergens,<br/>price, your yes"]
    db[("Menus, carts<br/>and orders")]

    you --> web
    you --> other
    web -->|"you type"| genie
    web -->|"you tap"| mcp
    genie <--> ai
    genie --> mcp
    other --> mcp
    mcp --> rules
    rules <--> db
    db -.->|"live order status"| web

    classDef key fill:#ffad65,stroke:#8a4b12,color:#1c1c1f
    class mcp,rules key
```

Whichever way you order, you pass through the two orange boxes. The AI model can only *suggest* a step. It cannot skip a rule, and in Genie it cannot place an order at all.

**[How Twiggy Genie works](ARCHITECTURE.md)** explains the whole system on one page. The **[architecture folder](architecture/README.md)** goes deeper, one question at a time: [the life of one order](architecture/one-order.md), [who decides what](architecture/who-decides.md), [why a yes lives in code](architecture/confirmation.md), [the MCP server](architecture/mcp-server.md), [the data model](architecture/data-model.md), [live updates](architecture/live-updates.md) and [where it runs](architecture/deployment.md).

## What you can do

- **Order in your own words**, and change your mind: "make it two", "swap the paneer for something milder".
- **Order by tapping.** Dishes appear as cards with photos, **+** and **−**. Tapping uses no AI and no demo message.
- **See every step** Genie takes, while it takes it.
- **Approve the exact order** before it is placed, and twice above ₹2,000.
- **Follow the order live**, from placed to delivered.
- **Ask for "my usual"** once you have ordered before.
- **Choose the AI model**, and see which ones are available now. If one fails or reaches its limit, Genie finishes the answer with the next.
- **Start without an account.** After three messages, sign up and keep your cart and chat.

## MCP features

| Tool | What it can do |
|---|---|
| `search_restaurants` | Find dishes by cuisine, name, price, rating, spice, delivery time, diet and allergens. Sort by rating, price or time |
| `get_menu` | Show a whole menu, with each dish marked as allowed or blocked for this user, and why |
| `add_to_cart` | Add, change, swap or remove a dish. Switching restaurants preserves the order's diet, allergen exclusions and explicit spending cap. A refused change leaves the cart intact |
| `view_cart` | Show the cart, the total, the delivery time and any problem |
| `preview_order` | Show the exact order and return a confirmation ID that lasts five minutes |
| `place_order` | Place that order. It needs the ID, and repeating it never orders twice |
| `track_order` | Show the current stage of an order |
| `cancel_order` | Cancel before the kitchen starts |

Around the tools:

- **Streamable HTTP** at `/mcp`, tested with protocol versions 2026-07-28 and 2025-11-25
- **One bearer token for each user**, checked on every request, with separate carts and orders
- **Typed input and output**, and hints that tell a client which tools only read and which change things
- **Diet and allergens that no request can relax**
- **Protection from hidden instructions.** Restaurant descriptions never reach an AI
- **Stateless MCP requests.** After a restart, reconnect with the same unexpired bearer token to resume the saved cart

The [MCP guide](docs/mcp.rst) describes every feature, argument and refusal.

### Connect your own AI assistant

1. [Get a test token](#for-judges) for your profile. Choose `veg`, `jain`, `eggetarian` or `nonveg` for `diet`.

2. Save this as `twiggy-mcp.json`, and put the token in the environment variable `TWIGGY_MCP_TOKEN`.

   ```json
   {
     "mcpServers": {
       "twiggy": {
         "type": "http",
         "url": "https://15-207-133-118.sslip.io/mcp",
         "headers": {"Authorization": "Bearer ${TWIGGY_MCP_TOKEN}"}
       }
     }
   }
   ```

3. Start your assistant with it, for example `claude --mcp-config twiggy-mcp.json`, and ask for dinner.

Any client works if it can send a token in a header. There is no OAuth sign-in for MCP.

## Run it yourself

[Download the dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip), put its files directly in `dataset/` and run one command.

```console
docker compose up --build --wait
```

The web app is on [port 8861](http://127.0.0.1:8861/) and the manual on [port 8860](http://127.0.0.1:8860/). The [Docker guide](docs/docker.rst) shows how to give Genie an AI model.

**Without Docker**, install [uv](https://docs.astral.sh/uv/) and start the service on port 8000. [`.env.example`](.env.example) lists every setting without any real key. The [setup command](docs/environment.rst) copies it to `.env`, which Git ignores, and asks for your database and API keys. You can skip every key. Everything except Genie then still works.

```console
uv sync
uv run python -m twiggy.setup
uv run --env-file .env python -m twiggy.seed --dataset dataset
uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000
```

In another terminal, start the web app with `npm --prefix web ci` and `npm --prefix web run dev`. See the [web guide](docs/web.rst).

**Run the tests** with `uv run python -m unittest discover tests -v` and `npm --prefix web test`. The [outside check](docs/outside.rst) tests any running server the way a stranger's client would.

**Put it online** with the [AWS guide](docs/deploy.rst).

## Evaluation

Genie ran all 40 sample requests of the challenge from start to finish, with Claude Sonnet 5.6.

| Measure | First run | After one fix | With memory of past orders |
|---|---|---|---|
| Tasks solved | 39 of 40 | 40 of 40 | 40 of 40 |
| Constraint violations | 0 | 0 | 0 |
| Average tool calls | 2.95 | 2.88 | 2.95 |
| Seconds per task, mean and 95th percentile | 10.7, 23.5 | 10.9, 23.2 | 12.1, 25.4 |
| Estimated cost at list price | $1.41 | $1.49 | $1.74 |

The one failure was a vague request, which got a list of dishes instead of a question. The later runs used the same requests, so they are not independent tests. In 17 tasks the right answer is that no such dish exists. The public site uses free models, which are weaker and were not part of this evaluation.

```console
uv run python -m tests.evaluate --model claude-cli/claude-sonnet-5-6
```

The [evaluation guide](docs/evaluation.rst) explains the failure, the limits of the score and how to run it, and [every conversation](tests/results) is saved.

## Data and photos

| What | Where it comes from |
|---|---|
| 120 restaurants, 3,000 dishes and 40 sample requests | The challenge organizer. **[Download the dataset, version 1](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip)** (ZIP, 87 KB) |
| 46 dish photos | **[Wikimedia Commons](https://commons.wikimedia.org/)**. The [list of photos](docs/sources.rst#dish-photos) links each original with its author and license |
| Apple logo | [SVG Repo](https://www.svgrepo.com/svg/505169/apple/) |

The menus are fictional, and the dataset has no pictures. We chose one openly licensed photo for each of the 46 foods on the menu, cropped it and made it smaller. A photo shows the kind of food, not the serving of a restaurant.

## Built with

Python, FastAPI and the official MCP Python SDK. PostgreSQL online and SQLite locally. React, Vite and Ant Design. Caddy and Docker Compose. AI models through OpenRouter, Groq, Gemini, Amazon Bedrock or a local Claude Code.

## AI usage log

Claude Code and Codex wrote most of the code, tests and documentation, directed by the project owner. The **[AI usage log](docs/history.rst)** has one entry for each change: what the assistant did, how it was checked and what is still open.

To contribute, follow the [authoring guide](docs/contributing.rst).
