"""What only a PostgreSQL server can get wrong. The other files repeat every scenario there.

Start the disposable server and set its address:

    docker compose --profile test up --wait test-db
    TWIGGY_TEST_POSTGRES=postgresql://postgres:twiggy-test@127.0.0.1:55432
"""
import contextlib
import io
import os
import sqlite3
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest import mock

import httpx2

from tests.databases import SERVER, new_database
from tests.test_genie import PREVIEW, Script
from tests.test_seed import small_catalogue
from tests.test_mcp import running_server
from twiggy import accounts, postgres, seed
from twiggy.api import create_app
from twiggy.database import SCHEMA, open_database, serve_database, transaction

ROOT = Path(__file__).resolve().parents[1]
PROFILE = {"diet": "veg", "allergens": [], "city": "Pune", "budget": 500}


class Schema(unittest.TestCase):
    """These checks need no server."""

    def test_every_table_is_translated(self):
        """No SQLite-only word is left, and the limits stay."""
        text = postgres._translate(SCHEMA)
        for word in ("STRICT", "INTEGER", "json_type(", " REAL"):
            self.assertNotIn(word, text)
        self.assertEqual(text.count("CREATE TABLE"), SCHEMA.count("CREATE TABLE"))
        self.assertEqual(text.count("CHECK"), SCHEMA.count("CHECK"))
        with self.assertRaises(ValueError):
            postgres._translate("CREATE TABLE a (b TEXT);")


@unittest.skipUnless(SERVER, "TWIGGY_TEST_POSTGRES is not set")
class Server(unittest.TestCase):
    """Use a real PostgreSQL server."""

    def setUp(self):
        self.address = new_database(self)

    def seeded(self):
        """Create the tables with one small menu."""
        with closing(open_database(self.address)) as connection:
            seed.seed_catalogue(connection, *small_catalogue())

    def test_other_tables_are_left_alone(self):
        """A database that already has its own users and orders keeps them unchanged."""
        import psycopg
        with psycopg.connect(self.address, autocommit=True) as mine:
            mine.execute("CREATE TABLE users (name TEXT); INSERT INTO users VALUES ('mine')")
            mine.execute("CREATE TABLE orders (id INT); INSERT INTO orders VALUES (7)")
            self.seeded()
            with closing(open_database(self.address)) as connection:
                self.assertEqual(accounts.create_user(connection, accounts.normalize_profile(**PROFILE)), 1)
                self.assertEqual(connection.execute("SELECT count(*) FROM orders").fetchone()[0], 0)
            self.assertEqual(mine.execute("SELECT * FROM users").fetchall(), [("mine",)])
            self.assertEqual(mine.execute("SELECT * FROM orders").fetchall(), [(7,)])
            self.assertEqual(mine.execute("SELECT count(*) FROM pg_tables WHERE schemaname = 'public'").fetchone(), (2,))

    def test_limits_are_enforced_by_the_database(self):
        """Bad values are refused even if the code above missed them, and errors repeat no stored value."""
        self.seeded()
        with closing(open_database(self.address)) as connection:
            for statement in ("UPDATE dishes SET price = 0", "UPDATE dishes SET allergens = '{}'",
                              "UPDATE dishes SET restaurant_id = 'R9'", "UPDATE dishes SET veg_type = 'secretvalue'",
                              "INSERT INTO access_tokens VALUES ('secretvalue', 99, 1)"):
                with self.subTest(statement), self.assertRaises(sqlite3.IntegrityError) as caught:
                    connection.execute(statement)
                self.assertNotIn("secretvalue", str(caught.exception))
            self.assertEqual(connection.execute("SELECT rating FROM dishes ORDER BY id").fetchone()["rating"], 4.2)

    def test_connection_errors_hide_the_address(self):
        """A failure names the likely cause, in the seed command too, and never the address."""
        host = SERVER.split("@")[1]
        cases = ((f"postgresql://postgres:hunter2@{host}/postgres", "password was refused"),
                 (f"{SERVER}/no_such_database", "does not exist"),
                 ("postgresql://postgres:hun/ter2@127.0.0.1:1/x", "Seed failed"),
                 ("postgresql://postgres:hunter2@127.0.0.1:1/x?connect_timeout=2", "No server answered"),
                 ("postgresql://postgres:hunter2@127.0.0.1:55432/x?ter2=1", "not valid"))
        for address, reason in cases:
            with self.subTest(reason):
                printed = io.StringIO()
                with contextlib.redirect_stderr(printed), \
                        mock.patch.object(seed, "load_catalogue", return_value=small_catalogue()), \
                        mock.patch.dict(os.environ, {"TWIGGY_DATABASE": address}):
                    self.assertEqual(seed.main([]), 1)
                self.assertIn(reason, printed.getvalue())
                for part in ("hunter2", "ter2", "twiggy-test", "127.0.0.1"):
                    self.assertNotIn(part, printed.getvalue())

    def test_text_that_postgres_cannot_hold(self):
        """A NUL character is stored as the usual replacement mark instead of failing."""
        with closing(open_database(self.address)) as connection:
            user = accounts.create_user(connection, accounts.normalize_profile(**PROFILE, address="1\0 Road 100% ?"))
            self.assertEqual(accounts.get_profile(connection, user)["address"], "1\ufffd Road 100% ?")

    def test_second_writer_waits_then_gives_up(self):
        """Writers run one at a time. One that waits too long fails and changes nothing."""
        with closing(open_database(self.address)) as first, closing(open_database(self.address)) as second, \
                mock.patch.object(postgres, "LOCK_WAIT", "300ms"):
            with transaction(first):
                start = time.monotonic()
                with self.assertRaises(sqlite3.OperationalError), transaction(second):
                    self.fail("Two writers at once")
                self.assertGreater(time.monotonic() - start, 0.25)
            with transaction(second):
                pass
            with self.assertRaises(sqlite3.Error), transaction(second, write=False):
                second.execute("DELETE FROM users")

    def test_parallel_first_start(self):
        """Several servers may create the tables at the same moment."""
        with ThreadPoolExecutor(6) as pool:
            for connection in pool.map(lambda _: open_database(self.address), range(6)):
                self.assertEqual(connection.execute("SELECT count(*) FROM users").fetchone()[0], 0)
                connection.close()

    def test_lost_connections_are_replaced(self):
        """After the server drops every connection, the next request works."""
        import psycopg
        with serve_database(self.address):
            def read():
                """Use a shared connection."""
                with closing(open_database(self.address, create=False)) as connection:
                    return connection.execute("SELECT count(*) FROM users").fetchone()[0]
            self.assertEqual(read(), 0)
            with psycopg.connect(SERVER, autocommit=True) as admin:
                killed = admin.execute("SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity "
                                       "WHERE datname = %s", (self.address.rsplit("/", 1)[1],)).fetchone()[0]
            self.assertGreater(killed, 0)
            self.assertEqual(read(), 0)

    def test_many_chats_at_once(self):
        """More chats than shared connections all finish, so none waits for a connection it holds itself."""
        self.seeded()
        scripts = {}

        async def model(messages, tools):
            """Give every chat its own script, found by the user's own message."""
            text = next(m["content"] for m in reversed(messages) if m["role"] == "user")
            script = scripts.setdefault(text, Script())
            if not script.seen:
                script.steps = [("add_to_cart", {"dish_id": "D1"}), PREVIEW]
            return await script(messages, tools)
        app = create_app(self.address, ask_model=model)
        with running_server(app) as (base, _), httpx2.Client(base_url=base, timeout=60) as client, \
                ThreadPoolExecutor(60) as pool:
            def chat(number):
                """Make a user, chat until a preview, and order."""
                token = client.post("/api/eval/token", json=PROFILE).json()["token"]
                auth = {"Authorization": f"Bearer {token}"}
                first = client.post("/api/chat", headers=auth, json={"turn": 0, "text": f"poha {number}"})
                second = client.post("/api/chat", headers=auth, json={"turn": 1, "text": "yes"})
                return first.status_code, first.json().get("kind"), second.status_code, second.json().get("kind")
            self.assertEqual(set(pool.map(chat, range(60))), {(200, "approval", 200, "placed")})
        with closing(open_database(self.address)) as connection:
            self.assertEqual(connection.execute("SELECT count(*), count(DISTINCT user_id) FROM orders")
                             .fetchone(), (60, 60))


if __name__ == "__main__":
    unittest.main()
