"""Give each test its own empty database, SQLite by default.

Set TWIGGY_TEST_POSTGRES to the address of a disposable PostgreSQL server to run
the same tests there. Each test gets a new database, which is dropped afterwards.
Never point it at a server that holds real data.
"""
import os
import tempfile
import uuid
from pathlib import Path

SERVER = os.environ.get("TWIGGY_TEST_POSTGRES", "")


def admin(statement):
    """Run one statement on the test server itself."""
    import psycopg
    with psycopg.connect(SERVER, autocommit=True, connect_timeout=10) as connection:
        connection.execute(statement)


def new_database(case, *, memory=False):
    """Return the path or address of a new database that lasts as long as the test or class."""
    per_class = isinstance(case, type)
    if SERVER:
        name = f"twiggy_test_{uuid.uuid4().hex}"
        admin(f"CREATE DATABASE {name}")
        (case.addClassCleanup if per_class else case.addCleanup)(admin, f"DROP DATABASE {name} WITH (FORCE)")
        return f"{SERVER.rstrip('/')}/{name}"
    if memory:
        return ":memory:"
    folder = (case.enterClassContext if per_class else case.enterContext)(tempfile.TemporaryDirectory())
    return Path(folder) / "test.db"


def break_writes(connection, event):
    """Make a write fail with the message 'simulated', for example 'BEFORE INSERT ON orders'."""
    if SERVER:
        connection.execute("CREATE OR REPLACE FUNCTION stop() RETURNS trigger LANGUAGE plpgsql AS "
                           "$$ BEGIN RAISE EXCEPTION 'simulated'; END $$")
        write, _, condition = event.partition(" WHEN ")
        connection.execute(f"CREATE TRIGGER stop {write} FOR EACH ROW {condition and f'WHEN {condition}'} "
                           "EXECUTE FUNCTION stop()")
    else:
        connection.execute(f"CREATE TEMP TRIGGER stop {event} BEGIN SELECT RAISE(ABORT, 'simulated'); END")


def allow_writes(connection, event):
    """Remove the fault that break_writes added."""
    connection.execute("DROP TRIGGER stop" + (f" ON {event.split(' ON ')[1].split()[0]}" if SERVER else ""))
