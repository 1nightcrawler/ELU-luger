import unittest

from app import create_app, db
from app.models import Book, BookProgress, User


class BookMapFlowTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_home_redirects_directly_to_book_map(self):
        db.session.add_all([
            Book(
                title="Unique Test Book",
                author="Unique Test Author",
                pages=123,
                is_available=True,
            ),
            Book(
                title="Additional Test Book",
                author="Second Test Author",
                pages=456,
                is_available=True,
            ),
        ])
        db.session.commit()
        client = self.app.test_client()

        home_page = client.get("/")
        self.assertEqual(home_page.status_code, 302)
        self.assertTrue(home_page.headers["Location"].endswith("/book-map"))

        map_page = client.get("/", follow_redirects=True)
        self.assertEqual(map_page.status_code, 200)
        self.assertIn(b"Juku", map_page.data)
        self.assertIn(b"Unique Test Book", map_page.data)
        self.assertIn(b"Unique Test Author", map_page.data)
        self.assertIn(b"Additional Test Book", map_page.data)
        self.assertIn(b"Second Test Author", map_page.data)
        self.assertNotIn(b"Demo login", map_page.data)
        self.assertNotIn(b"DEMO", map_page.data)
        self.assertIn(b'href="/book/info/1"', map_page.data)
        self.assertIn(b'href="/book/info/2"', map_page.data)

        book_info_page = client.get("/book/info/1")
        self.assertEqual(book_info_page.status_code, 200)
        self.assertIn(b'href="/book-map"', book_info_page.data)
        self.assertIn(b"Unique Test Book", book_info_page.data)
        self.assertIn(b"Unique Test Author", book_info_page.data)

        reader_page = client.get("/book/content/1")
        self.assertEqual(reader_page.status_code, 200)
        self.assertIn(b'href="/book/info/1"', reader_page.data)
        self.assertIn(b"Unique Test Book", reader_page.data)
        self.assertIn(b"Unique Test Author", reader_page.data)
        self.assertIn(b'id="highlighter-layer"', reader_page.data)
        self.assertEqual(User.query.count(), 0)
        self.assertEqual(BookProgress.query.count(), 0)

    def test_book_map_shows_empty_state_when_no_books_exist(self):
        client = self.app.test_client()
        map_page = client.get("/book-map")

        self.assertEqual(map_page.status_code, 200)
        self.assertIn(b"No books are available yet.", map_page.data)
