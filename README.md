# Twiggy Genie

Build and serve the interactive documentation from the repository root with Docker Compose.

```console
docker compose up --build --wait docs
```

Open the [menu explorer](http://127.0.0.1:8860/). Select **Try example**, then exclude **Peanut** to see how the price, time and diet filters combine. The [Python tutorial](docs/dataexplo.rst) reproduces the result using the same 144 synthetic dishes.

The documentation build runs the notebook and checks the function examples. Document each function alongside its implementation, follow the [authoring guide](docs/contributing.rst), and record changes in the [documentation and AI-use log](docs/history.rst).

## Seed the catalogue

Place the challenge files in `dataset/` as described in the [test plan](tests/README.md), then create the local database. Python 3.14 is enough.

```console
python -m twiggy.seed --dataset dataset --database twiggy.db
python -m unittest tests.test_seed -v
```

The [seed guide](docs/seed.rst) lists the checks that reject an unsafe or incomplete catalogue.

## Run the service

Install [uv](https://docs.astral.sh/uv/), then start the service on port 8000.

```console
uv sync
uv run python -m twiggy.setup
uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000
uv run python -m unittest discover tests -v
```

It supports sign-up, login, logout, profiles and `POST /api/eval/token`. See the [accounts guide](docs/accounts.rst) for requests and security choices.

The [setup command](docs/environment.rst) asks for your API keys, fills in the other settings and writes `.env`, which Git ignores. You can skip a key and add it later.

AI assistants connect to `/mcp` with the token from `POST /api/eval/token`. All eight tools work. `search_restaurants` finds open restaurants whose dishes match every filter, with [estimated delivery times](docs/discovery.rst). `add_to_cart` and `view_cart` keep a [safe cart](docs/cart.rst) for each user. `preview_order` shows the exact order and returns a [short-lived confirmation ID](docs/approval.rst), and `place_order` uses that ID to [place one simulated order](docs/orders.rst). `track_order` and `cancel_order` [follow or stop it](docs/tracking.rst). `get_menu` lists a menu and marks each dish as allowed or blocked for that user by the [diet and allergen rules](docs/eligibility.rst). The [MCP guide](docs/mcp.rst) has a client configuration, and an [outside check](docs/outside.rst) tests any running server.

[Genie](docs/genie.rst), the chat assistant, answers at `POST /api/chat`. Its ordering rules are tested with a scripted model, and it has not been tested with a real AI model yet. The web page is not built yet. The [ordering contract](docs/tools.rst) lists the tools and the [test plan](tests/README.md) describes the expected behavior.
