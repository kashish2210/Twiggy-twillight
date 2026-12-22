"""Create a local .env file by asking for the API keys.

Run ``uv run python -m twiggy.setup``. The settings, their defaults and the help
texts come from ``.env.example``. Only the standard library is used.
"""
import getpass
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTING = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
SECRET = re.compile(r"_(KEY|TOKEN|SECRET|PASSWORD)$")
# A value outside these characters could end early or be read differently in a .env file.
SAFE = re.compile(r"[A-Za-z0-9._~+/=:@%-]+")


def _settings(text):
    """Map each setting to its value and the comment lines right above it."""
    found, comments = {}, []
    for line in text.splitlines():
        match = SETTING.match(line)
        if match:
            found[match[1]] = (match[2].strip().strip("'\""), comments)
        comments = [*comments, line] if line.startswith("#") else []
    return found


def missing_keys(template, current=""):
    """List the API keys that still need a value.

    Parameters
    ----------
    template : str
        Text of ``.env.example``.
    current : str, optional
        Text of an existing ``.env``.

    Returns
    -------
    list of tuple
        Name and help text of each empty setting whose name ends in ``_KEY``,
        ``_TOKEN``, ``_SECRET`` or ``_PASSWORD``.

    Examples
    --------
    >>> from twiggy.setup import missing_keys
    >>> template = "# For the chat.\\nCHAT_API_KEY=\\nPORT=8000\\n"
    >>> missing_keys(template)
    [('CHAT_API_KEY', 'For the chat.')]
    >>> missing_keys(template, "CHAT_API_KEY=abc")
    []
    """
    have = _settings(current)
    return [(name, "\n".join(line.lstrip("# ") for line in comments))
            for name, (value, comments) in _settings(template).items()
            if SECRET.search(name) and not value and not have.get(name, ("",))[0]]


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
        New values by name. They fill only empty settings.

    Returns
    -------
    str
        Text for ``.env``.

    Raises
    ------
    ValueError
        If an answer has a space or another character that is not safe in the
        file. The message does not repeat the value.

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
        if value and not SAFE.fullmatch(value):
            raise ValueError(f"{name} has a space or a character that a key cannot have")
    text = current if current.strip() else template
    have = _settings(text)
    lines = []
    for line in text.splitlines():
        match = SETTING.match(line)
        if match and not have[match[1]][0] and answers.get(match[1]):
            line = f"{match[1]}={answers[match[1]]}"
        lines.append(line)
    for name, (value, comments) in _settings(template).items():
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
    """Ask for each missing key and write .env.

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
    answers, wanted = {}, missing_keys(template, current)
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
                    print(f"{error}. Please paste it again.")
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
        if not answers[name]:
            print(f"{name} is still empty. Run this command again to add it.")
    print("\nNext, load the menus and start the server:\n"
          "  uv run python -m twiggy.seed --dataset dataset --database twiggy.db\n"
          "  uv run --env-file .env uvicorn twiggy.api:create_app --factory --port 8000")
    return 0


if __name__ == "__main__":
    sys.exit(main())
