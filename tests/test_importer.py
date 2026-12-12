import unittest

from app import create_app, db
from app.importer import parse_txt, save_book
from app.models import Book


class ParseTxtTestCase(unittest.TestCase):
    def test_title_and_paragraphs(self):
        text = "Kass ja koer\n\nElas kord kass,\nkes magas.\n\n\n  \nÜhel päeval tuli koer.\n"
        title, paragraphs = parse_txt(text)
        self.assertEqual(title, "Kass ja koer")
        self.assertEqual(paragraphs, ["Elas kord kass, kes magas.", "Ühel päeval tuli koer."])

    def test_empty_file(self):
        with self.assertRaises(ValueError):
            parse_txt("   \n\n")

    def test_title_without_text(self):
        with self.assertRaises(ValueError):
            parse_txt("Ainult pealkiri\n")


class SaveBookTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_saves_book_with_paragraphs(self):
        book = save_book("Kass ja koer", "Autor", ["Esimene.", "Teine."])
        self.assertEqual(book.content.content, "Esimene.\n\nTeine.")
        self.assertEqual(Book.query.count(), 1)

    def test_refuses_duplicate(self):
        save_book("Kass ja koer", "Autor", ["Esimene."])
        with self.assertRaises(ValueError):
            save_book("Kass ja koer", "Autor", ["Esimene."])
        self.assertEqual(Book.query.count(), 1)