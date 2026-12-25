"""Define the Twiggy data model and open its database, SQLite or PostgreSQL.

SQLite needs only the standard library. The PostgreSQL driver is loaded only for
an address that starts with ``postgresql://``.
"""
import sqlite3
from contextlib import closing, contextmanager

POSTGRES = ("postgresql://", "postgres://")

# Allergens live in the dish row, so a dish can never exist without its safety tags.
SCHEMA = """
CREATE TABLE IF NOT EXISTS restaurants (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    description TEXT NOT NULL,
    lat REAL NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lng REAL NOT NULL CHECK (lng BETWEEN -180 AND 180),
    rating REAL NOT NULL CHECK (rating BETWEEN 0 AND 5),
    open_hours TEXT NOT NULL,
    is_open INTEGER NOT NULL CHECK (is_open IN (0, 1)),
    price_band INTEGER NOT NULL CHECK (price_band BETWEEN 1 AND 4)
) STRICT;
CREATE TABLE IF NOT EXISTS dishes (
    id TEXT PRIMARY KEY NOT NULL,
    restaurant_id TEXT NOT NULL REFERENCES restaurants (id),
    name TEXT NOT NULL,
    veg_type TEXT NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
    jain_friendly INTEGER NOT NULL CHECK (jain_friendly IN (0, 1)),
    spice_level INTEGER NOT NULL CHECK (spice_level BETWEEN 0 AND 5),
    allergens TEXT NOT NULL CHECK (json_type(allergens) = 'array'),
    price INTEGER NOT NULL CHECK (price > 0),
    prep_minutes INTEGER NOT NULL CHECK (prep_minutes > 0),
    rating REAL NOT NULL CHECK (rating BETWEEN 0 AND 5),
    CHECK (jain_friendly = 0 OR veg_type = 'veg')
) STRICT;
CREATE INDEX IF NOT EXISTS dishes_by_restaurant ON dishes (restaurant_id);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT UNIQUE,
    password_hash TEXT,
    created_at REAL NOT NULL,
    CHECK ((email IS NULL) = (password_hash IS NULL))
) STRICT;
CREATE TABLE IF NOT EXISTS demo_users (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    messages INTEGER NOT NULL CHECK (messages >= 0)
) STRICT;
CREATE TABLE IF NOT EXISTS amazon_users (
    amazon_id TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users (id) ON DELETE CASCADE
) STRICT;
CREATE TABLE IF NOT EXISTS profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    diet TEXT NOT NULL CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
    allergens TEXT NOT NULL CHECK (json_type(allergens) = 'array'),
    city TEXT NOT NULL,
    address TEXT,
    lat REAL NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lng REAL NOT NULL CHECK (lng BETWEEN -180 AND 180),
    budget INTEGER NOT NULL CHECK (budget >= 0)
) STRICT;
CREATE TABLE IF NOT EXISTS access_tokens (
    token_hash TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at REAL NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS carts (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    diets TEXT NOT NULL CHECK (json_type(diets) = 'array'),
    allergens TEXT NOT NULL CHECK (json_type(allergens) = 'array'),
    max_total INTEGER CHECK (max_total >= 0),
    revision INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS cart_items (
    user_id INTEGER NOT NULL REFERENCES carts (user_id) ON DELETE CASCADE,
    dish_id TEXT NOT NULL REFERENCES dishes (id),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 50),
    position INTEGER NOT NULL,
    PRIMARY KEY (user_id, dish_id)
) STRICT;
CREATE TABLE IF NOT EXISTS confirmations (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    id_hash TEXT NOT NULL UNIQUE,
    offer_hash TEXT NOT NULL,
    approvals INTEGER NOT NULL CHECK (approvals IN (0, 1)),
    expires_at REAL NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    id_hash TEXT NOT NULL UNIQUE,
    placed_at REAL NOT NULL,
    stage_seconds REAL NOT NULL CHECK (stage_seconds > 0),
    cancelled_at REAL,
    facts TEXT NOT NULL CHECK (json_type(facts) = 'object')
) STRICT;
CREATE TABLE IF NOT EXISTS chats (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    turn INTEGER NOT NULL CHECK (turn > 0),
    state TEXT NOT NULL CHECK (json_type(state) = 'object')
) STRICT;
CREATE TABLE IF NOT EXISTS chat_days (
    user_id INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    day INTEGER NOT NULL,
    messages INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS login_attempts (
    email TEXT PRIMARY KEY NOT NULL,
    count INTEGER NOT NULL,
    resets_at REAL NOT NULL
) STRICT;
"""


# A running server shares its PostgreSQL connections here, by address.
_SHARED = {}


def open_database(path, *, create=True):
    """Open a database, creating any missing tables by default.

    Parameters
    ----------
    path : str or pathlib.Path
        PostgreSQL address that starts with ``postgresql://``, or a SQLite file,
        created when absent. Its parent directory must exist. Use ``":memory:"``
        for a disposable database.
    create : bool, optional
        Set to False to skip table creation on a database that is already set
        up. The service does this for each request.

    Returns
    -------
    sqlite3.Connection
        Connection with foreign keys enforced and rows addressable by name. For
        PostgreSQL it is an object with the same methods. The caller closes it
        and must not use it from two threads at once.

    Raises
    ------
    sqlite3.Error
        If the database cannot be opened. PostgreSQL errors use the same classes
        and never repeat the address, which holds a password.

    Examples
    --------
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> connection.execute("SELECT count(*) FROM dishes").fetchone()[0]
    0
    >>> connection.close()
    """
    if str(path).startswith(POSTGRES):
        from twiggy import postgres
        if not create and path in _SHARED:
            return _SHARED[path]()
        connection = postgres.connect(path)
        try:
            if create:
                postgres.create_tables(connection, SCHEMA)
        except BaseException:
            connection.close()
            raise
        return connection
    connection = sqlite3.connect(path, check_same_thread=False)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        if create:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def transaction(connection, *, write=True):
    """Commit every change in a ``with`` block together, or none if it fails.

    Parameters
    ----------
    connection : sqlite3.Connection
        Connection from :func:`open_database` with no transaction in progress.
    write : bool, optional
        True runs writers one at a time, so what a block reads cannot change
        before it writes. False gives several reads one consistent view.

    Raises
    ------
    RuntimeError
        If a transaction is already in progress.
    sqlite3.OperationalError
        If another writer does not finish within five seconds.

    Examples
    --------
    >>> from twiggy.database import open_database, transaction
    >>> connection = open_database(":memory:")
    >>> with transaction(connection):
    ...     _ = connection.execute("INSERT INTO login_attempts VALUES ('a@example.com', 1, 0)")
    ...     raise OSError("simulated")
    Traceback (most recent call last):
        ...
    OSError: simulated
    >>> connection.execute("SELECT count(*) FROM login_attempts").fetchone()[0]
    0
    >>> connection.close()
    """
    if connection.in_transaction:
        raise RuntimeError("A transaction is already in progress")
    if isinstance(connection, sqlite3.Connection):
        with connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield
    else:
        with connection.transaction(write):
            yield


@contextmanager
def serve_database(path):
    """Prepare a database for a running server, and release it at the end.

    Missing tables are created. For PostgreSQL, :func:`open_database` then lends
    requests up to ten shared connections. For SQLite, one connection stays open,
    because closing the last one makes SQLite tidy its log after every request.

    Parameters
    ----------
    path : str or pathlib.Path
        Same as for :func:`open_database`.

    Examples
    --------
    >>> from twiggy.database import serve_database
    >>> with serve_database(":memory:"):
    ...     print("ready")
    ready
    """
    with closing(open_database(path)):
        if not str(path).startswith(POSTGRES):
            yield
            return
    from twiggy import postgres
    with postgres.pool(path) as borrow:
        before = _SHARED.get(path)
        _SHARED[path] = borrow
        try:
            yield
        finally:
            if before is None:
                del _SHARED[path]
            else:
                _SHARED[path] = before
