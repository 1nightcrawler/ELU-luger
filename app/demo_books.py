from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_CONTENT_DIR = PROJECT_ROOT / "content" / "demo"
LIBAHUNT_COVER_PATH = DEMO_CONTENT_DIR / "libahunt_cover.jpg"
PLACEHOLDER_COVER_PATH = PROJECT_ROOT / "app" / "static" / "assets" / "placeholder_book_cover.jpg"

LIBAHUNT_DEMO_BOOK = {
    "id": "libahunt",
    "title": "Libahunt",
    "author": "August Kitzberg",
    "year": None,
    "pages": None,
    "is_available": True,
}


def get_libahunt_cover_path():
    if LIBAHUNT_COVER_PATH.is_file():
        return LIBAHUNT_COVER_PATH
    return PLACEHOLDER_COVER_PATH


def read_libahunt_content():
    return (DEMO_CONTENT_DIR / "libahunt-act1.txt").read_text(encoding="utf-8")
