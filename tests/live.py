"""Run the application on a real local socket for tests."""
import contextlib
import logging
import socket
import threading
import time

import uvicorn


@contextlib.contextmanager
def running_server(app):
    """Serve an app on a free port. Yield its base URL and captured log messages."""
    records = []
    handler = logging.Handler()
    handler.emit = lambda record: records.append(record.getMessage())
    root, web = logging.getLogger(), logging.getLogger("uvicorn")
    access = logging.getLogger("uvicorn.access")
    previous = web.propagate, access.level
    root.addHandler(handler)
    web.addHandler(handler)
    # Capture requests without printing them in the test output.
    web.propagate = False
    access.setLevel(logging.INFO)
    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            server = uvicorn.Server(uvicorn.Config(app, log_config=None))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started and thread.is_alive() and time.monotonic() < deadline:
                    time.sleep(0.02)
                if not server.started:
                    raise RuntimeError("The test server did not start")
                yield f"http://127.0.0.1:{listener.getsockname()[1]}", records
            finally:
                server.should_exit = True
                thread.join(10)
    finally:
        root.removeHandler(handler)
        web.removeHandler(handler)
        web.propagate = previous[0]
        access.setLevel(previous[1])
