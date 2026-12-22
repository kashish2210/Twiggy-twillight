"""Use a PostgreSQL server through the parts of the sqlite3 interface that Twiggy needs.

Only :mod:`twiggy.database` imports this module, and only for a PostgreSQL
address, because it needs the psycopg driver. Twiggy keeps its tables in a schema
named ``twiggy``, so tables that already exist in the same database are left alone.
"""
import re
import sqlite3
from contextlib import contextmanager

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.pq import TransactionStatus
from psycopg_pool import ConnectionPool

# All writers take this lock, so they run one at a time exactly as they do with SQLite.
WRITER_LOCK = 1953982311
LOCK_WAIT = "5s"
POOL_SIZE = 10
# Known causes of a failed connection. The driver's own text can repeat parts of the address.
REASONS = (("password authentication failed", "The user name or password was refused"),
           ("no password supplied", "The address has no password"),
           ("does not exist", "The database or user does not exist"),
           ("ssl", "The server and the address disagree about SSL"),
           ("too many", "The server has no free connections"),
           ("refused", "No server answered at this host and port"),
           ("timeout", "No server answered at this host and port"),
           ("resolve", "The host name is unknown"), ("getaddrinfo", "The host name is unknown"))


class Row(tuple):
    """A result row that is readable by position or by column name, like sqlite3.Row."""

    def keys(self):
        """List the column names, which also lets dict() convert a row."""
        return list(self.index)

    def __getitem__(self, key):
        """Return a value by column name or position."""
        return super().__getitem__(self.index[key] if isinstance(key, str) else key)


def _rows(cursor):
    """Build rows that know the column names of this result."""
    names = {column.name: number for number, column in enumerate(cursor.description or ())}
    return type("Row", (Row,), {"index": names})


@contextmanager
def _same_errors():
    """Raise driver errors as the sqlite3 classes of the same name.

    Both follow Python's database standard, so callers handle one set of errors.
    Only the main message is kept, because details can repeat stored values.
    """
    try:
        yield
    except psycopg.Error as error:
        for name in ("IntegrityError", "DataError", "ProgrammingError", "NotSupportedError",
                     "InternalError", "OperationalError", "DatabaseError", "InterfaceError", "Error"):
            if isinstance(error, getattr(psycopg, name)):
                raise getattr(sqlite3, name)(
                    error.diag.message_primary or f"PostgreSQL failed ({type(error).__name__})") from None
        raise


def _options(address):
    """Check the address and return the connection settings, without repeating it in an error."""
    try:
        given = conninfo_to_dict(address)
    except psycopg.Error:
        raise sqlite3.OperationalError(
            "The PostgreSQL address is not valid. Use postgresql://user:password@host:5432/name. "
            "Write special characters in the password as percent codes") from None
    # Prepared statements would fail behind a connection pooler.
    return {"autocommit": True, "prepare_threshold": None, "row_factory": _rows,
            "connect_timeout": given.get("connect_timeout", 10)}


def _use_schema(raw):
    """Look for tables only in Twiggy's own schema."""
    raw.execute("SET search_path TO twiggy")


def _open(address):
    """Open one connection, or say plainly why it failed."""
    options = _options(address)
    try:
        raw = psycopg.connect(address, **options)
    except psycopg.Error as error:
        text = str(error).lower()
        reason = next((reason for part, reason in REASONS if part in text), "Check the address")
        raise sqlite3.OperationalError(f"Could not connect to PostgreSQL. {reason}") from None
    try:
        _use_schema(raw)
    except BaseException:
        raw.close()
        raise
    return raw


def _translate(schema):
    """Turn the SQLite table definitions into PostgreSQL ones with the same limits."""
    for pattern, replacement in (
            (r"\) STRICT;", ");"),
            (r"json_type\((\w+)\)", r"json_typeof(\1::json)"),
            # Compare and sort text by its bytes, as SQLite does.
            (r"\bTEXT\b", 'TEXT COLLATE "C"'),
            (r"\bREAL\b", "DOUBLE PRECISION"),
            (r"(?m)^    id INTEGER PRIMARY KEY,", "    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"),
            (r"\bINTEGER\b", "BIGINT"),
            # SQLite numbers its rows by itself. Orders placed at the same moment need that number.
            (r"(EXISTS orders \()", r"\1\n    rowid BIGINT GENERATED ALWAYS AS IDENTITY,")):
        schema, changed = re.subn(pattern, replacement, schema)
        if not changed:
            raise ValueError(f"The schema no longer contains {pattern}")
    return schema


class Connection:
    """The part of a sqlite3 connection that Twiggy uses, on a PostgreSQL server."""

    def __init__(self, raw, give_back):
        self._raw, self._give_back = raw, give_back

    @staticmethod
    def _sql(sql):
        """Use the driver's placeholder instead of a question mark."""
        return sql.replace("%", "%%").replace("?", "%s")

    @staticmethod
    def _values(values):
        """Replace NUL characters, which PostgreSQL text cannot hold, with the usual marker."""
        return [value.replace("\0", "\ufffd") if isinstance(value, str) else value for value in values]

    def execute(self, sql, values=()):
        """Run one statement and return its cursor. Outside a transaction it is saved at once."""
        with _same_errors():
            if not values:
                return self._raw.execute(sql)
            return self._raw.execute(self._sql(sql), self._values(values))

    def executemany(self, sql, rows):
        """Run one statement for many rows in a single exchange with the server."""
        with _same_errors():
            cursor = self._raw.cursor()
            cursor.executemany(self._sql(sql), [self._values(row) for row in rows])
            return cursor

    @property
    def in_transaction(self):
        """Tell whether a transaction is open."""
        return self._raw.info.transaction_status != TransactionStatus.IDLE

    @contextmanager
    def transaction(self, write):
        """Commit everything in the block, or nothing if it fails."""
        with _same_errors(), self._raw.transaction():
            if write:
                # A later statement sees everything that the previous writer committed.
                self._raw.execute(f"SELECT set_config('lock_timeout', '{LOCK_WAIT}', true), "
                                  f"pg_advisory_xact_lock({WRITER_LOCK})")
            else:
                self._raw.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            yield

    def close(self):
        """Close the connection or return it to the pool. Repeating it is safe."""
        raw, self._raw = self._raw, None
        if raw is not None:
            self._give_back(raw)


def connect(address):
    """Open a separate connection."""
    return Connection(_open(address), lambda raw: raw.close())


def create_tables(connection, schema):
    """Create Twiggy's schema and any missing tables."""
    with connection.transaction(True):
        # Asking first lets a user without the right to create schemas use a prepared one.
        if connection.execute("SELECT to_regnamespace('twiggy')").fetchone()[0] is None:
            connection.execute("CREATE SCHEMA twiggy")
        connection.execute(_translate(schema))


@contextmanager
def pool(address):
    """Share up to ten open connections. Yield a function that lends one."""
    options = _options(address)
    with ConnectionPool(address, kwargs=options, min_size=1, max_size=POOL_SIZE, timeout=10,
                        configure=_use_schema, check=ConnectionPool.check_connection, open=True) as shared:
        def lend():
            """Wait up to ten seconds for a free connection. Closing it returns it."""
            with _same_errors():
                return Connection(shared.getconn(), shared.putconn)
        yield lend
