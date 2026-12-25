"""Manage users, delivery profiles, passwords and bearer tokens.

Every function receives an open connection from
:func:`twiggy.database.open_database`. The module uses only the standard library
and never logs or stores a raw password or token.
"""
import hashlib
import hmac
import json
import math
import re
import secrets
import threading
import time

from twiggy.database import transaction
from twiggy.seed import ALLERGENS

DIETS = ("veg", "jain", "eggetarian", "nonveg")
DEFAULT_BUDGET = 500
MAX_BUDGET = 10_000_000
TOKEN_SECONDS = 7 * 24 * 60 * 60
LOGIN_LIMIT = 10
LOGIN_WINDOW_SECONDS = 15 * 60

# Median restaurant coordinates per city, used when a profile has no coordinates.
CITY_POINTS = {
    "Bengaluru": (12.961940, 77.595915), "Chennai": (13.063035, 80.266845),
    "Delhi": (28.622730, 77.215905), "Hyderabad": (17.381755, 78.458080),
    "Mumbai": (19.052700, 72.871245), "Pune": (18.512070, 73.869630),
}
# Everyday words for catalogue tags. A bare "nuts" excludes both nut tags.
ALLERGEN_ALIASES = {
    "peanuts": {"peanut"}, "groundnut": {"peanut"}, "groundnuts": {"peanut"},
    "tree_nuts": {"tree_nut"}, "nut": {"peanut", "tree_nut"}, "nuts": {"peanut", "tree_nut"},
    "eggs": {"egg"}, "milk": {"dairy"}, "soya": {"soy"},
}

# scrypt cost N, r, p from the OWASP password storage guidance. About 16 MB per hash.
PASSWORD_COST = (2 ** 14, 8, 5)
_HASH_SLOTS = threading.BoundedSemaphore(4)


class AccountError(ValueError):
    """Reject account input. The message is safe to show to the caller."""


class EmailTaken(AccountError):
    """Report that an account already uses this email."""


class NoAccount(AccountError):
    """Report that nobody has signed up with this Amazon account."""


class InvalidCredentials(AccountError):
    """Report a failed login without revealing whether the email exists."""


class TooManyAttempts(AccountError):
    """Report that logins for this email are paused."""


def normalize_allergens(names):
    """Convert allergen names to catalogue tags, rejecting any unknown name.

    Parameters
    ----------
    names : iterable of str
        Tags or common equivalents in any letter case. Spaces and hyphens
        match underscores.

    Returns
    -------
    list of str
        Distinct catalogue tags in alphabetical order. The word "nuts"
        conservatively becomes both peanut and tree_nut.

    Raises
    ------
    AccountError
        If a name is unknown, because ignoring it would drop a restriction.

    Examples
    --------
    >>> from twiggy.accounts import normalize_allergens
    >>> normalize_allergens(["Peanuts", "tree nut"])
    ['peanut', 'tree_nut']
    >>> normalize_allergens(["nuts"])
    ['peanut', 'tree_nut']
    >>> normalize_allergens(["sesame"])
    Traceback (most recent call last):
        ...
    twiggy.accounts.AccountError: allergens: use dairy, egg, gluten, peanut, shellfish, soy, tree_nut
    """
    tags = set()
    for name in [names] if isinstance(names, str) else names:
        key = re.sub(r"[\s_-]+", "_", name.strip().casefold())
        if key not in ALLERGENS and key not in ALLERGEN_ALIASES:
            raise AccountError("allergens: use " + ", ".join(sorted(ALLERGENS)))
        tags |= ALLERGEN_ALIASES.get(key, {key})
    return sorted(tags)


def normalize_profile(*, diet, allergens, city, budget=None, address=None, lat=None, lng=None):
    """Check a delivery profile and fill in its documented defaults.

    Parameters
    ----------
    diet : str
        Exactly veg, jain, eggetarian or nonveg.
    allergens : iterable of str
        Names accepted by :func:`normalize_allergens`. Pass an empty list for none.
    city : str
        One of the six served cities, in any letter case.
    budget : int, float or None, optional
        Default spending limit in rupees. Fractions round down. Omit for ₹500.
    address : str or None, optional
        Delivery address shown to the user. It is not geocoded.
    lat, lng : float or None, optional
        Delivery coordinates in degrees, supplied together. Omit both to use the
        median restaurant location of the city.

    Returns
    -------
    dict
        Complete profile with catalogue spelling and coordinates.

    Raises
    ------
    AccountError
        If any value is unknown, incomplete or out of range.

    Examples
    --------
    >>> from twiggy.accounts import normalize_profile
    >>> profile = normalize_profile(diet="veg", allergens=[], city="pune")
    >>> profile["city"], profile["budget"], profile["lat"]
    ('Pune', 500, 18.51207)
    >>> normalize_profile(diet="veg", allergens=[], city="Pune", budget=-1)
    Traceback (most recent call last):
        ...
    twiggy.accounts.AccountError: budget: use a number from 0 to 10000000
    """
    if diet not in DIETS:
        raise AccountError("diet: use " + ", ".join(DIETS))
    known = {name.casefold(): name for name in CITY_POINTS}
    if city.strip().casefold() not in known:
        raise AccountError("city: use " + ", ".join(CITY_POINTS))
    city = known[city.strip().casefold()]
    budget = DEFAULT_BUDGET if budget is None else budget
    if not 0 <= budget <= MAX_BUDGET:
        raise AccountError(f"budget: use a number from 0 to {MAX_BUDGET}")
    if (lat is None) != (lng is None):
        raise AccountError("lat, lng: supply both or neither")
    if lat is None:
        lat, lng = CITY_POINTS[city]
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise AccountError("lat, lng: outside the valid range")
    return {"diet": diet, "allergens": normalize_allergens(allergens), "city": city,
            "address": (address or "").strip() or None, "lat": lat, "lng": lng,
            "budget": math.floor(budget)}


def _hash_password(password, salt, cost):
    """Derive a password hash, limiting how many run at once to bound memory."""
    n, r, p = cost
    with _HASH_SLOTS:
        return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p).hex()


def _encode_password(password):
    """Return a self-describing hash with a fresh random salt."""
    salt = secrets.token_bytes(16)
    cost = PASSWORD_COST
    return "$".join(["scrypt", *map(str, cost), salt.hex(), _hash_password(password, salt, cost)])


def _password_matches(password, encoded):
    """Compare a password with a stored hash in constant time."""
    _, n, r, p, salt, expected = encoded.split("$")
    actual = _hash_password(password, bytes.fromhex(salt), (int(n), int(r), int(p)))
    return hmac.compare_digest(actual, expected)


def _write_profile(connection, user_id, profile):
    """Insert or fully replace one user's profile."""
    values = {**profile, "allergens": json.dumps(profile["allergens"]), "user_id": user_id}
    names = ", ".join(values)
    updates = ", ".join(f"{name} = excluded.{name}" for name in values)
    connection.execute(f"INSERT INTO profiles ({names}) VALUES ({', '.join('?' * len(values))}) "
                       f"ON CONFLICT (user_id) DO UPDATE SET {updates}", tuple(values.values()))


def _add_user(connection, profile, now, email=None, encoded=None, demo_id=None):
    """Add a user, or give a demo user a lasting account. Call it inside a transaction."""
    if demo_id is not None and connection.execute(
            "DELETE FROM demo_users WHERE user_id = ? RETURNING user_id", (demo_id,)).fetchone():
        # Writers run one at a time, so nobody can take the email between these two statements.
        if email is not None and connection.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            raise EmailTaken("email: already registered")
        connection.execute("UPDATE users SET email = ?, password_hash = ? WHERE id = ?", (email, encoded, demo_id))
        user_id = demo_id
    else:
        created = connection.execute(
            "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT (email) DO NOTHING RETURNING id",
            (email, encoded, time.time() if now is None else now)).fetchone()
        if created is None:
            raise EmailTaken("email: already registered")
        user_id = created[0]
    if profile is not None:
        _write_profile(connection, user_id, profile)
    return user_id


def create_user(connection, profile, *, email=None, password=None, now=None, demo_id=None):
    """Create a user and profile together, optionally with a login.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    profile : dict
        Result of :func:`normalize_profile`.
    email, password : str or None, optional
        Login details, supplied together. Omit both for an evaluator user who
        can only use an issued token. Passwords need 8 to 128 characters.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.
    demo_id : int or None, optional
        Demo user who signs up now, from :func:`authenticate`. The same user then
        keeps the cart, chat and orders. The ID of any other user is ignored.

    Returns
    -------
    int
        New user ID. Every call creates a separate user, except for a demo user.

    Raises
    ------
    EmailTaken
        If the email is registered, ignoring letter case.
    AccountError
        If the email or password is unacceptable.

    Examples
    --------
    >>> from twiggy.accounts import create_user, normalize_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> profile = normalize_profile(diet="veg", allergens=[], city="Pune")
    >>> create_user(connection, profile), create_user(connection, profile)
    (1, 2)
    >>> create_user(connection, profile, email="demo@example.com", password="short")
    Traceback (most recent call last):
        ...
    twiggy.accounts.AccountError: password: use 8 to 128 characters
    >>> connection.close()
    """
    encoded = None
    if email is not None or password is not None:
        email = (email or "").strip().lower()
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise AccountError("email: enter a valid address")
        if not 8 <= len(password or "") <= 128:
            raise AccountError("password: use 8 to 128 characters")
        encoded = _encode_password(password)
    with transaction(connection):
        return _add_user(connection, profile, now, email, encoded, demo_id)


def create_demo(connection, profile, *, now=None):
    """Create a user who may only try a few chat messages before signing up.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    profile : dict
        Result of :func:`normalize_profile`.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    int
        New user ID. :func:`create_user` and :func:`amazon_user` can turn it into a
        lasting account.

    Examples
    --------
    >>> from twiggy.accounts import create_demo, create_user, demo_messages, normalize_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> profile = normalize_profile(diet="veg", allergens=[], city="Pune")
    >>> demo = create_demo(connection, profile)
    >>> demo_messages(connection, demo)
    0
    >>> create_user(connection, profile, email="a@example.com", password="eight or more", demo_id=demo) == demo
    True
    >>> demo_messages(connection, demo) is None
    True
    >>> connection.close()
    """
    with transaction(connection):
        user_id = _add_user(connection, profile, now)
        connection.execute("INSERT INTO demo_users VALUES (?, 0)", (user_id,))
    return user_id


def demo_messages(connection, user_id, *, add=0):
    """Tell how many chat messages a demo user has had answered.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        User ID from :func:`authenticate`, never from request input.
    add : int, optional
        Number of newly answered messages to count first.

    Returns
    -------
    int or None
        Messages so far, or None if this is not a demo user.

    Examples
    --------
    >>> from twiggy.accounts import create_demo, demo_messages, normalize_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> demo = create_demo(connection, normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> demo_messages(connection, demo, add=1), demo_messages(connection, demo), demo_messages(connection, 99)
    (1, 1, None)
    >>> connection.close()
    """
    if add:
        with transaction(connection):
            connection.execute("UPDATE demo_users SET messages = messages + ? WHERE user_id = ?", (add, user_id))
    row = connection.execute("SELECT messages FROM demo_users WHERE user_id = ?", (user_id,)).fetchone()
    return row["messages"] if row else None


def amazon_user(connection, amazon_id, profile=None, *, now=None, demo_id=None):
    """Find the user of an Amazon account, or sign that person up.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    amazon_id : str
        Result of :func:`twiggy.amazon.account_id`, never from request input.
    profile : dict or None, optional
        Result of :func:`normalize_profile`, used only for a new account. Without it
        a demo user keeps the current profile.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.
    demo_id : int or None, optional
        Demo user who signs up now, as for :func:`create_user`.

    Returns
    -------
    int
        ID of the user. An existing account keeps its own profile, cart and chat.

    Raises
    ------
    NoAccount
        If the account is new, and there is neither a profile nor a demo user. A diet
        and allergens are never guessed.

    Examples
    --------
    >>> from twiggy.accounts import amazon_user, normalize_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> amazon_user(connection, "amzn1.account.A")
    Traceback (most recent call last):
        ...
    twiggy.accounts.NoAccount: This Amazon account is new here. Choose Create account first
    >>> user = amazon_user(connection, "amzn1.account.A", normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> amazon_user(connection, "amzn1.account.A") == user
    True
    >>> connection.close()
    """
    with transaction(connection):
        known = connection.execute("SELECT user_id FROM amazon_users WHERE amazon_id = ?", (amazon_id,)).fetchone()
        if known:
            return known["user_id"]
        if profile is None and (demo_id is None or demo_messages(connection, demo_id) is None):
            raise NoAccount("This Amazon account is new here. Choose Create account first")
        user_id = _add_user(connection, profile, now, demo_id=demo_id)
        connection.execute("INSERT INTO amazon_users VALUES (?, ?)", (amazon_id, user_id))
        return user_id


def log_in(connection, email, password, *, now=None):
    """Check a login and return its user ID.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    email, password : str
        Submitted login details. Email letter case is ignored.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    int
        ID of the matching user.

    Raises
    ------
    InvalidCredentials
        If the email is unknown or the password is wrong. Both cases use the
        same message and the same hashing work.
    TooManyAttempts
        After ten failures for one email within 15 minutes, even if this
        password is correct.

    Notes
    -----
    Each attempt is counted before the password is checked, so parallel guesses
    cannot exceed the limit. A successful login clears the count.

    Examples
    --------
    >>> from twiggy.accounts import log_in
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> log_in(connection, "nobody@example.com", "wrong password")
    Traceback (most recent call last):
        ...
    twiggy.accounts.InvalidCredentials: Incorrect email or password
    >>> connection.close()
    """
    now = time.time() if now is None else now
    email = email.strip().lower()
    with transaction(connection):
        connection.execute("DELETE FROM login_attempts WHERE resets_at <= ?", (now,))
        count = connection.execute(
            "INSERT INTO login_attempts VALUES (?, 1, ?) ON CONFLICT (email) "
            "DO UPDATE SET count = login_attempts.count + 1 RETURNING count",
            (email, now + LOGIN_WINDOW_SECONDS)).fetchone()[0]
        if count > LOGIN_LIMIT:
            raise TooManyAttempts("Too many login attempts. Try again later")
    user = connection.execute("SELECT id, password_hash FROM users WHERE email = ?",
                              (email,)).fetchone()
    unusable = "$".join(["scrypt", *map(str, PASSWORD_COST), "00" * 16, "00" * 64])
    if not _password_matches(password, user["password_hash"] if user else unusable) or not user:
        raise InvalidCredentials("Incorrect email or password")
    with transaction(connection):
        connection.execute("DELETE FROM login_attempts WHERE email = ?", (email,))
    return user["id"]


def _token_hash(token):
    """Hash a random token for lookup, so a database copy reveals no credential."""
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(connection, user_id, *, now=None):
    """Issue a bearer token for one user, valid for seven days.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        Existing user who will own the token.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    str
        Random token. Only its hash is stored, so it cannot be shown again.

    Raises
    ------
    sqlite3.IntegrityError
        If the user does not exist.

    Examples
    --------
    >>> from twiggy.accounts import authenticate, create_user, issue_token, normalize_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> user = create_user(connection, normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> token = issue_token(connection, user, now=0)
    >>> authenticate(connection, token, now=604799) == user
    True
    >>> authenticate(connection, token, now=604800) is None
    True
    >>> connection.close()
    """
    now = time.time() if now is None else now
    token = secrets.token_urlsafe(32)
    with transaction(connection):
        connection.execute("DELETE FROM access_tokens WHERE expires_at <= ?", (now,))
        connection.execute("INSERT INTO access_tokens VALUES (?, ?, ?)",
                           (_token_hash(token), user_id, now + TOKEN_SECONDS))
    return token


def authenticate(connection, token, *, now=None):
    """Find the user who owns a current token.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    token : str
        Bearer value without the scheme name.
    now : float or None, optional
        Unix time in seconds. Defaults to the current time.

    Returns
    -------
    int or None
        User ID, or None when the token is unknown, revoked or expired.

    Examples
    --------
    >>> from twiggy.accounts import authenticate
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> authenticate(connection, "made-up") is None
    True
    >>> connection.close()
    """
    row = connection.execute(
        "SELECT user_id FROM access_tokens WHERE token_hash = ? AND expires_at > ?",
        (_token_hash(token), time.time() if now is None else now)).fetchone()
    return row["user_id"] if row else None


def revoke_token(connection, token):
    """End one token immediately. Other tokens for the user keep working.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    token : str
        Bearer value to revoke. An unknown value has no effect.

    Returns
    -------
    None
        The token can no longer authenticate.

    Examples
    --------
    >>> from twiggy.accounts import revoke_token
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> revoke_token(connection, "made-up")
    >>> connection.close()
    """
    with transaction(connection):
        connection.execute("DELETE FROM access_tokens WHERE token_hash = ?", (_token_hash(token),))


def get_profile(connection, user_id):
    """Read one user's email and delivery profile.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        User ID from :func:`authenticate`, never from request input.

    Returns
    -------
    dict
        Profile fields plus ``email``, which is None for an evaluator user.

    Raises
    ------
    LookupError
        If the user does not exist.

    Examples
    --------
    >>> from twiggy.accounts import create_user, get_profile, normalize_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> user = create_user(connection, normalize_profile(diet="jain", allergens=["soy"], city="Delhi"))
    >>> get_profile(connection, user)["allergens"]
    ['soy']
    >>> get_profile(connection, 99)
    Traceback (most recent call last):
        ...
    LookupError: Unknown user
    >>> connection.close()
    """
    row = connection.execute(
        "SELECT email, diet, allergens, city, address, lat, lng, budget FROM profiles "
        "JOIN users ON users.id = user_id WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        raise LookupError("Unknown user")
    return {**dict(row), "allergens": json.loads(row["allergens"])}


def replace_profile(connection, user_id, profile):
    """Replace every profile field for one user.

    Parameters
    ----------
    connection : sqlite3.Connection
        Open application database.
    user_id : int
        User ID from :func:`authenticate`, never from request input.
    profile : dict
        Result of :func:`normalize_profile`. Replacing the whole profile means
        a new city can never keep the old address or coordinates.

    Returns
    -------
    None
        The next read shows the new profile. Any order preview must be repeated,
        even if the profile is later changed back.

    Raises
    ------
    sqlite3.IntegrityError
        If the user does not exist.

    Examples
    --------
    >>> from twiggy.accounts import create_user, get_profile, normalize_profile, replace_profile
    >>> from twiggy.database import open_database
    >>> connection = open_database(":memory:")
    >>> user = create_user(connection, normalize_profile(diet="veg", allergens=[], city="Delhi"))
    >>> replace_profile(connection, user, normalize_profile(diet="veg", allergens=[], city="Pune"))
    >>> get_profile(connection, user)["city"]
    'Pune'
    >>> connection.close()
    """
    with transaction(connection):
        _write_profile(connection, user_id, profile)
        connection.execute("DELETE FROM confirmations WHERE user_id = ?", (user_id,))
