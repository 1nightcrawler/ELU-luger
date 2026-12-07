import unittest

from app import create_app, db
from app.models import BookProgress, User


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

    def test_demo_book_map_opens_book_content(self):
        client = self.app.test_client()

        home_page = client.get("/")
        self.assertEqual(home_page.status_code, 200)
        self.assertIn(b'action="/book-map/demo"', home_page.data)

        map_page = client.get("/book-map/demo?name=Alex")
        self.assertEqual(map_page.status_code, 200)
        self.assertIn(b"Alex", map_page.data)
        self.assertIn(b"Kevade", map_page.data)
        self.assertIn(b'href="/book/content/1"', map_page.data)

        reader_page = client.get("/book/content/1")
        self.assertEqual(reader_page.status_code, 200)
        self.assertIn(b'id="highlighter-layer"', reader_page.data)
        self.assertEqual(User.query.count(), 0)
        self.assertEqual(BookProgress.query.count(), 0)

    def test_demo_requires_a_name_and_escapes_it(self):
        client = self.app.test_client()
        blank_name = client.get("/book-map/demo?name=")
        self.assertEqual(blank_name.status_code, 400)

        escaped_name = client.get("/book-map/demo?name=%3Cscript%3E")
        self.assertEqual(escaped_name.status_code, 200)
        self.assertIn(b"&lt;script&gt;", escaped_name.data)
