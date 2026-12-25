"""Build an offline manual from the documentation directory and verify its examples."""
import csv
import doctest
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "examples"))
sys.path.insert(0, str(ROOT.parent))
import catalogue
from twiggy import accounts, amazon, approval, cart, catalogue as store, database, eligibility, genie, memory, model, orders, search, seed, setup

# Each documented module and the pages holding its reference.
REFERENCES = ((catalogue, "api.rst"), (seed, "seed.rst"),
              (accounts, "accounts.rst"), (amazon, "accounts.rst"), (database, "environment.rst"),
              (store, "mcp.rst"), (eligibility, "eligibility.rst"),
              (search, "discovery.rst"), (cart, "cart.rst"), (approval, "approval.rst"),
              (orders, "orders.rst", "tracking.rst"),
              (genie, "genie.rst"), (memory, "genie.rst"), (model, "genie.rst"), (setup, "environment.rst"))


def verify_module(module, *pages):
    """Require a reference entry and a passing example for each public function."""
    entries = [line for page in pages for line in (ROOT / page).read_text(encoding="utf-8").splitlines()]
    for name, func in inspect.getmembers(module, inspect.isfunction):
        if name.startswith("_") or func.__module__ != module.__name__:
            continue
        doc = inspect.getdoc(func) or ""
        if f".. autofunction:: {name}" not in entries or ">>>" not in doc:
            raise ValueError(f"Missing reference or example for {name}")
    result = doctest.testmod(module)
    if result.failed or result.attempted == 0:
        raise ValueError(f"Docstring checks failed for {module.__name__}")
    return result.attempted


def verify_page_names():
    """Reject page names that Sphinx overwrites with its own generated pages."""
    for name in ("search", "genindex", "py-modindex"):
        if (ROOT / f"{name}.rst").exists():
            raise ValueError(f"Rename {name}.rst. Sphinx generates a page with this name")


def verify_examples(rows):
    """Check example coverage, catalogue relationships and the public notebook."""
    attempted = sum(verify_module(*reference) for reference in REFERENCES)
    if len(rows) != 144 or len({r["id"] for r in rows}) != 144:
        raise ValueError("Expected 144 distinct examples")
    for row in rows:
        if row["eta_minutes"] != row["prep_minutes"] + row["travel_minutes"]:
            raise ValueError(row["id"])
    notebook = json.loads((ROOT / "notebooks" / "menu.ipynb").read_text(encoding="utf-8"))
    scope = {}
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), "menu.ipynb", "exec"), scope)
    if [r["id"] for r in scope["filtered"]] != [
        "EX-002", "EX-004", "EX-008", "EX-009", "EX-011", "EX-016", "EX-019", "EX-021"
    ]:
        raise ValueError("Notebook result changed. Review the tutorial and explorer.")
    print(f"Verified {attempted} docstring examples and the notebook.")


def export_menu(rows):
    """Write equivalent JSON and CSV downloads for the static site."""
    target = ROOT / "_generated"
    target.mkdir(exist_ok=True)
    (target / "sample-menu.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    with (target / "sample-menu.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "allergens": ";".join(row["allergens"])})


def main():
    """Run the checks before serving any generated HTML."""
    os.chdir(ROOT)
    rows = catalogue.sample_menu()
    verify_page_names()
    verify_examples(rows)
    export_menu(rows)
    for builder in ("doctest", "html"):
        subprocess.run([sys.executable, "-m", "sphinx", "-W", "-E", "-b", builder,
                        ".", f"_build/{builder}"], check=True)


if __name__ == "__main__":
    main()
