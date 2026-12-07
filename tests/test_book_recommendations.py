import unittest

from app import create_app, db
from app.models import Book, BookCategory, BookProgressStatus, User, UserCategoryPreference
from app.services.recommendations import create_starter_choices
from app.services.progression import select_starter


class RecommendationServiceTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_create_and_select_starter_choice(self):
        user = User(
            name="Test reader",
            email="reader@example.test",
            password_hash="test-only",
        )
        category = BookCategory(name="Adventure")
        db.session.add_all([user, category])
        db.session.flush()

        user.category_preferences.append(
            UserCategoryPreference(category=category, weight=2.0)
        )
        db.session.add_all([
            Book(
                title=f"Book {i}",
                author="Test author",
                is_available=True,
                categories=[category],
            )
            for i in range(6)
        ])
        db.session.flush()

        choices = create_starter_choices(user)
        db.session.flush()

        self.assertEqual(len(choices), 4)
        self.assertTrue(all(
            row.status == BookProgressStatus.STARTER_CHOICE
            for row in choices
        ))

        # Repeated calls return the saved choices, not a new random set.
        again = create_starter_choices(user)
        self.assertEqual(
            {row.id for row in choices},
            {row.id for row in again},
        )

        selected = choices[0]
        select_starter(user, selected)

        self.assertEqual(selected.status, BookProgressStatus.IN_PROGRESS)
        self.assertTrue(all(
            row.status == BookProgressStatus.DISMISSED
            for row in choices
            if row.id != selected.id
        ))