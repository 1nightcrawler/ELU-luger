"""Import books from files into the database."""

from . import db
from .models import Book, BookContent
import re
from pathlib import Path


def read_text_file(path):
    """Read a text file as UTF-8, falling back to Windows-1257 for old Estonian files."""
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1257")


def parse_txt(text):
    """Split a plain-text book into (title, paragraphs).

    The first non-empty line is the title. Paragraphs are separated by blank
    lines; line breaks inside a paragraph are joined with spaces.
    """
    lines = text.strip().splitlines()
    if not lines:
        raise ValueError("The file is empty.")

    title = lines[0].strip()
    body = "\n".join(lines[1:])

    paragraphs = []
    for block in re.split(r"\n\s*\n", body):
        paragraph = " ".join(block.split())
        if paragraph:
            paragraphs.append(paragraph)

    if not paragraphs:
        raise ValueError("The file has a title but no text.")
    return title, paragraphs


def save_book(title, author, paragraphs):
    """Create a Book with its text. Refuses a book that is already imported."""
    if len(title) > 100:
        raise ValueError("The title is longer than 100 characters.")
    if len(author) > 80:
        raise ValueError("The author name is longer than 80 characters.")
    if Book.query.filter_by(title=title, author=author).first():
        raise ValueError(f'"{title}" by {author} is already in the database.')

    book = Book(title=title, author=author, is_available=True)
    book.content = BookContent(content="\n\n".join(paragraphs))
    db.session.add(book)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return book