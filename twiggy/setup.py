"""Create a local .env file by asking for the database address and the API keys.

Run ``uv run python -m twiggy.setup``. The settings, their defaults and the help
texts come from ``.env.example``. Only the standard library is used.
"""
import getpass
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SETTING = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
SECRET = re.compile(r"_(KEY|TOKEN|SECRET|PASSWORD)$")
# A value outside these characters could end early or be read differently in a .env file.
SAFE = re.compile(r"[A-Za-z0-9._~+/=:@%?&!*,\[\]-]+")
# This setting has a default, but the question is still worth asking. Its answer can hold a password.
DATABASE = "TWIGGY_DATABASE"
# Few people need this one, and it works only together with an ID that is typed by hand.
NOT_ASKED = "AMAZON_CLIENT_SECRET"


def _settings(text):
    """Map each setting to its value and the comment lines right above it."""
    found, comments = {}, []
    for line in text.splitlines():
        match = SETTING.match(line)
        if match:
            found[match[1]] = (match[2].strip().strip("'\""), comments)
        comments = [*comments, line] if line.startswith("#") else []
    return found


def _check(name, value):
    """Refuse a value that would not work, without repeating it."""
    if not SAFE.fullmatch(value):
        raise ValueError(f"{name} has a space or a character that is not allowed here. In a database "
                         "password, write special characters as percent codes, such as %23 for #")
    if name == DATABASE and not value.endswith((".db", ".sqlite")):
        try:
            parts = urlsplit(value)
            valid = parts.scheme in ("postgresql", "postgres") and parts.hostname and len(parts.path) > 1
            _ = parts.port
        except ValueError:
            valid = False
        if not valid:
            raise ValueError(f"{name} must look like postgresql://user:password@host:5432/name, "
                             "or be a file name that ends in .db")


def questions(template, current=""):
    """List the settings to ask for.

    Parameters
    ----------
    template : str
        Text of ``.env.example``.
    current : str, optional
        Text of an existing ``.env``.

    Returns
    -------
    list of tuple
        Name and help text of the database while it is still the default, and of
        each empty setting whose name ends in ``_KEY``, ``_TOKEN``, ``_SECRET``
        or ``_PASSWORD``.

    Examples
    --------
    >>> from twiggy.setup import questions
    >>> template = "# For the chat.\\nCHAT_API_KEY=\\nPORT=8000\\n"
    >>> questions(template)
    [('CHAT_API_KEY', 'For the chat.')]
    >>> questions(template, "CHAT_API_KEY=abc")
    []
    """
    have = _settings(current)
    return [(name, "\n".join(line.lstrip("# ") for line in comments))
            for name, (value, comments) in _settings(template).items()
            if have.get(name, ("",))[0] in ("", value) and (
                name == DATABASE or SECRET.search(name) and not value and name != NOT_ASKED)]


def build_env(template, current="", answers=None):
    """Combine the defaults, an existing file and new answers.

    Parameters
    ----------
    template : str
        Text of ``.env.example``.
    current : str, optional
        Text of an existing ``.env``. Its values, comments and extra settings
        are kept.
    answers : dict or None, optional
        New values by name. They replace only empty settings and defaults.

    Returns
    -------
    str
        Text for ``.env``.

    Raises
    ------
    ValueError
        If an answer has a space or another character that is not safe in the
        file, or is not a database address. The message does not repeat it.

    Examples
    --------
    >>> from twiggy.setup import build_env
    >>> template = "CHAT_API_KEY=\\nPORT=8000\\n"
    >>> print(build_env(template, answers={"CHAT_API_KEY": "abc"}), end="")
    CHAT_API_KEY=abc
    PORT=8000
    >>> print(build_env(template, "PORT=9000\\n", {"CHAT_API_KEY": "abc"}), end="")
    PORT=9000
    CHAT_API_KEY=abc
    """
    answers = answers or {}
    for name, value in answers.items():
        if value:
            _check(name, value)
    text = current if current.strip() else template
    have, defaults = _settings(text), _settings(template)
    lines = []
    for line in text.splitlines():
        match = SETTING.match(line)
        if match and answers.get(match[1]) and have[match[1]][0] in ("", defaults.get(match[1], ("",))[0]):
            line = f"{match[1]}={answers[match[1]]}"
        lines.append(line)
    for name, (value, comments) in defaults.items():
        if name not in have:
            lines += [*comments, f"{name}={answers.get(name) or value}"]
    return "\n".join(lines) + "\n"


def write_private(path, text):
    """Replace a file in one step, readable only by its owner where the system allows it.

    Parameters
    ----------
    path : pathlib.Path
        File to create or replace. If writing fails, the old file stays.
    text : str
        New content.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> from twiggy.setup import write_private
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     write_private(Path(folder) / ".env", "PORT=8000")
    ...     (Path(folder) / ".env").read_text()
    'PORT=8000'
    """
    # mkstemp creates the file for its owner only. The name matches the .env.* rule in .gitignore.
    handle, name = tempfile.mkstemp(prefix=".env.", dir=path.parent)
    try:
        with open(handle, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
        os.replace(name, path)
    except BaseException:
        os.unlink(name)
        raise


def main(folder=ROOT, ask=getpass.getpass):
    """Ask for the database and each missing key, and write .env.

    Parameters
    ----------
    folder : pathlib.Path, optional
        Folder that holds ``.env.example``.
    ask : callable, optional
        Shows a prompt and returns the hidden answer. Tests replace it.

    Returns
    -------
    int
        Exit code. It is 1 if the user stopped, and nothing is saved then.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> from twiggy.setup import main
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     _ = (Path(folder) / ".env.example").write_text("PORT=8000\\n")
    ...     code = main(Path(folder))  # doctest: +ELLIPSIS
    <BLANKLINE>
    Saved .env. ...
    >>> code
    0
    """
    target = folder / ".env"
    template = (folder / ".env.example").read_text(encoding="utf-8")
    current = target.read_text(encoding="utf-8-sig") if target.exists() else ""
    answers, wanted = {}, questions(template, current)
    hint = " If Ctrl+V does nothing, right-click to paste." if sys.platform == "win32" else ""
    try:
        for name, about in wanted:
            print(f"\n{about}\nPaste it and press Enter. It stays hidden. Press Enter alone to skip.{hint}")
            while True:
                answers[name] = ask(f"{name}: ").strip()
                try:
                    text = build_env(template, current, answers)
                    break
                except ValueError as error:
                    print(f"{error}. Please try again.")
            print(f"Received {len(answers[name])} characters." if answers[name] else "Skipped.")
    except (EOFError, KeyboardInterrupt):
        print("\nStopped. Nothing was saved.")
        return 1
    text = build_env(template, current, answers)
    if text == current:
        print("Your .env is already complete. Nothing was changed.")
    else:
        write_private(target, text)
        print(f"\nSaved {target.name}. Settings you already had were kept. Git ignores this file.")
    for name, _ in wanted:
        if name == DATABASE:
            print("Database: " + ("the one you gave." if answers[name] else "a local SQLite file."))
        elif not answers[name]:
            print(f"{name} is still empty. Run this command again to add it.")
    print("\nNext, start everything in Docker:\n"
          "  docker compose up --build --wait\n"
          "Or load the menus and start only the server:\n"
          "  uv run --env-file .env python -m twiggy.seed --dataset dataset\n"
          "  uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000")
    return 0


if __name__ == "__main__":
    sys.exit(main())
