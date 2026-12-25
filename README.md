# Twiggy Genie

Build and serve the interactive documentation from the repository root with Docker Compose.

```console
docker compose up --build --wait docs
```

Open the [menu explorer](http://127.0.0.1:8860/). Select **Try example**, then exclude **Peanut** to see how the price, time and diet filters combine. The [Python tutorial](docs/dataexplo.rst) reproduces the result using the same 144 synthetic dishes.

The documentation build runs the notebook and checks the function examples. Document each function alongside its implementation, follow the [authoring guide](docs/contributing.rst), and record changes in the [documentation and AI-use log](docs/history.rst).

## Run everything in Docker

Place the challenge files in `dataset/` and run one command.

```console
docker compose up --build --wait
```

The web app is on [port 8861](http://127.0.0.1:8861/) and the manual on [port 8860](http://127.0.0.1:8860/). The API and the menus start behind them, with the data in a SQLite file that Docker keeps. The [Docker guide](docs/docker.rst) shows how to give Genie an AI model.

## Run the service without Docker

Install [uv](https://docs.astral.sh/uv/) and place the challenge files in `dataset/` as described in the [test plan](tests/README.md). Then set up, load the menus and start the service on port 8000.

```console
uv sync
uv run python -m twiggy.setup
uv run --env-file .env python -m twiggy.seed --dataset dataset
uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000
```

The [setup command](docs/environment.rst) asks for your database and API keys, fills in the other settings and writes `.env`, which Git ignores. Use your own PostgreSQL, or press Enter for a local SQLite file. You can skip a key and add it later. The [seed guide](docs/seed.rst) lists the checks that reject an unsafe or incomplete catalogue.

Run the tests with `uv run python -m unittest discover tests -v`.

It supports sign-up, login, logout, profiles and `POST /api/eval/token`. See the [accounts guide](docs/accounts.rst) for requests and security choices.

AI assistants connect to `/mcp` with the token from `POST /api/eval/token`. All eight tools work. `search_restaurants` finds open restaurants whose dishes match every filter, with [estimated delivery times](docs/discovery.rst). `add_to_cart` and `view_cart` keep a [safe cart](docs/cart.rst) for each user. `preview_order` shows the exact order and returns a [short-lived confirmation ID](docs/approval.rst), and `place_order` uses that ID to [place one simulated order](docs/orders.rst). `track_order` and `cancel_order` [follow or stop it](docs/tracking.rst). `get_menu` lists a menu and marks each dish as allowed or blocked for that user by the [diet and allergen rules](docs/eligibility.rst). The [MCP guide](docs/mcp.rst) has a client configuration, and an [outside check](docs/outside.rst) tests any running server.

[Genie](docs/genie.rst), the chat assistant, answers at `POST /api/chat`, and `POST /api/chat/stream` shows its steps and words as they happen. `GET /api/orders/latest/stream` follows the newest order live. Genie also remembers [your usual](docs/genie.rst). Set `GENIE_MODEL=claude-cli/sonnet` to use your own Claude Code locally, or name an OpenRouter, Groq, Gemini or Amazon Bedrock model for a deployment. The [AWS guide](docs/deploy.rst) puts the manual and the app online as two separate deployments. The [ordering contract](docs/tools.rst) lists the tools and the [test plan](tests/README.md) describes the expected behavior.

Start the customizable Genie workspace with `npm --prefix web ci` and `npm --prefix web run dev` once the API is running. See the [web guide](docs/web.rst) for the browser URL, layout controls, verification, and deployment requirements.

## Evaluation

Genie ran all 40 sample requests of the challenge from start to finish, with Claude Sonnet 5.6.

| Measure | First run | After one fix | With memory of past orders |
|---|---|---|---|
| Tasks solved | 39 of 40 | 40 of 40 | 40 of 40 |
| Constraint violations | 0 | 0 | 0 |
| Average tool calls | 2.95 | 2.88 | 2.95 |
| Seconds per task, mean and 95th percentile | 10.7, 23.5 | 10.9, 23.2 | 12.1, 25.4 |
| Estimated cost at list price | $1.41 | $1.49 | $1.74 |

The one failure was a vague request, which got a list of dishes instead of a question. The later runs used the same requests, so they are not independent tests. In 17 tasks the right answer is that no such dish exists. The [evaluation guide](docs/evaluation.rst) explains the failure, the limits of the score and how to run it, and [every conversation](tests/results) is saved.
