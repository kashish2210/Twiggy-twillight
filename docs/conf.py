"""Sphinx configuration for the local Twiggy documentation."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "examples"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from catalogue import CITIES, sample_menu

project = "Twiggy Genie"
html_title = "Twiggy Genie Docs"
extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon", "sphinx.ext.doctest"]
autodoc_member_order = "bysource"
napoleon_numpy_docstring = True
napoleon_google_docstring = False
# Render descriptive NumPy parameter types as text, including the word "optional".
napoleon_use_param = False
nitpicky = True
# Standard-library types cannot be linked from an offline build.
nitpick_ignore = [("py:class", "callable"), ("py:class", "sqlite3.Connection"), ("py:exc", "sqlite3.Error"), ("py:exc", "sqlite3.OperationalError"),
                   ("py:exc", "sqlite3.IntegrityError")]
exclude_patterns = ["_build", "_generated"]
templates_path = ["_templates"]
html_theme = "basic"
html_static_path = ["_static", "../twiggy/static"]
html_css_files = ["manual.css"]
html_js_files = [("manual.js", {"defer": "defer"})]
html_extra_path = ["_generated"]
html_context = {"sample_rows": sample_menu(), "cities": CITIES}
html_show_sourcelink = False
html_copy_source = False
html_favicon = "../twiggy/static/logo.svg"
pygments_style = "friendly"
