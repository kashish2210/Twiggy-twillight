"""Check that every dish on the menu has the photo of its own food."""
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


if __name__ == "__main__":
    unittest.main()
