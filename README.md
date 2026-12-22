# Twiggy Genie

Build and serve the interactive documentation from the repository root with Docker Compose.

```console
docker compose up --build --wait docs
```

Open the [menu explorer](http://127.0.0.1:8846/). Select **Try example**, then exclude **Peanut** to see how the price, time and diet filters combine. The [Python tutorial](docs/dataexplo.rst) reproduces the result using the same 144 synthetic dishes.

The documentation build runs the notebook and checks the function examples. Document each function alongside its implementation, follow the [authoring guide](docs/contributing.rst), and record changes in the [documentation and AI-use log](docs/history.rst).

The ordering service is in planning. The [ordering contract](docs/tools.rst) and [test plan](tests/README.md) describe its expected behavior.
