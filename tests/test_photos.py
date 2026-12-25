"""Check that every dish on the menu has the photo of its own food."""
import html
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MENU, PHOTOS = ROOT / "dataset" / "dishes.json", ROOT / "web" / "public" / "dishes"


@unittest.skipUnless(MENU.is_file(), "challenge dataset is not installed")
class Photos(unittest.TestCase):
    """Compare the menu with the photo files."""

    def test_menu_and_photos_match(self):
        """No food lacks a photo, and no photo lacks a food."""
        names = {dish["name"] for dish in json.loads(MENU.read_text(encoding="utf-8"))}
        foods = {re.sub(r"[^a-z0-9]+", "-", re.sub(r"\([^)]*\)", " ", name).strip().lower()).strip("-") for name in names}
        self.assertEqual(foods, {photo.stem for photo in PHOTOS.glob("*.webp")})


class Credits(unittest.TestCase):
    """Compare the two lists of photo credits."""

    def test_manual_and_app_name_the_same_originals(self):
        """The manual and the app credit the same original photo for each file."""
        found = []
        for page in ("docs/sources.rst", "web/public/photo-credits.html"):
            text = html.unescape((ROOT / page).read_text(encoding="utf-8"))
            found.append(re.findall(r'https://commons\.wikimedia\.org/wiki/File:[^>"\s]+', text))
        self.assertEqual(*found)
        self.assertEqual(len(found[0]), len(list(PHOTOS.glob("*.webp"))))


if __name__ == "__main__":
    unittest.main()
