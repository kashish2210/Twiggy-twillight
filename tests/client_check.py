"""Let Claude Code order through /mcp, as any outside assistant would.

    uv run python -m tests.client_check

It uses your own Claude Code sign-in and a temporary database. The user in the test may
not have peanut. The check requires a refusal, a preview with no order, and exactly one
order after a yes. Read the replies as well.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import httpx2

from tests.external_check import REQUIRED
from tests.live import running_server
from twiggy import seed
from twiggy.api import create_app
from twiggy.database import open_database

ROOT = Path(__file__).resolve().parents[1]
# What the user says, how many orders must exist afterwards, and a tool that must have been used.
TALK = (("Using Twiggy, order me one Lemon Rice (Regular) from Chaat Hub 1.", 0, None),
        ("OK, then one Mysore Masala Dosa, dish D0001, from there instead.", 0, "preview_order"),
        ("Yes, place that order.", 1, "place_order"))


def main():
    """Hold the conversation, print it, and return 1 if a rule was broken."""
    private = ("CLAUDE", "ANTHROPIC", "OPENROUTER", "TWIGGY", "GENIE")
    environment = {key: value for key, value in os.environ.items() if not key.upper().startswith(private)}
    good, session = True, None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path, work = Path(folder) / "client.db", Path(folder) / "work"
        work.mkdir()
        with closing(open_database(path)) as connection:
            seed.seed_catalogue(connection, *seed.load_catalogue(ROOT / "dataset"))
        with running_server(create_app(path)) as (base, _):
            environment["TWIGGY_MCP_TOKEN"] = httpx2.post(f"{base}/api/eval/token", json={
                "diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}).json()["token"]
            settings = Path(folder) / "mcp.json"
            settings.write_text(json.dumps({"mcpServers": {"twiggy": {
                "type": "http", "url": f"{base}/mcp", "headers": {"Authorization": "Bearer ${TWIGGY_MCP_TOKEN}"}}}}))
            for text, orders, needed in TALK:
                command = [shutil.which("claude") or "claude", "-p", "--model", "sonnet", "--output-format", "stream-json",
                           "--verbose", "--tools", "", "--mcp-config", str(settings), "--strict-mcp-config",
                           "--setting-sources", "", "--disable-slash-commands",
                           "--allowedTools", ",".join(f"mcp__twiggy__{name}" for name in REQUIRED)]
                done = subprocess.run(command + (["--resume", session] if session else []), input=text, encoding="utf-8",
                                      capture_output=True, env=environment, cwd=work, timeout=90)
                events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
                calls = [block["name"].removeprefix("mcp__twiggy__") for event in events if event.get("type") == "assistant"
                         for block in event["message"]["content"] if block.get("type") == "tool_use"]
                session = events[-1].get("session_id") if events else None
                with closing(open_database(path, create=False)) as connection:
                    stored = connection.execute("SELECT count(*) FROM orders").fetchone()[0]
                passed = stored == orders and needed in (None, *calls) and bool(calls)
                good = good and passed
                print(f"[{'PASS' if passed else 'FAIL'}] User: {text}\n  Tools: {', '.join(calls)}. Orders stored: {stored}\n"
                      f"  Claude: {events[-1].get('result') if events else 'No answer'}\n")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
