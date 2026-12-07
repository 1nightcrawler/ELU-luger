import unittest
from unittest.mock import patch

from app import create_app, db
from app.models import (
    Book,
    BookCategory,
    BookProgress,
    BookProgressStatus,
    BookTest,
    BookTestSet,
    Classroom,
    ClassroomBookAssignment,
    Student,
    TestPlacement,
    TestSetVisibility,
    User,
    UserCategoryPreference,
)
from app.services.recommendations import (
    create_hidden_children,
    create_starter_choices,
    create_student_starter_choices,
    select_student_starter,
)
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

    def test_user_recommendations_use_preferences_and_diversify_categories(self):
        user = User(
            name="Preference reader",
            email="preference-reader@example.test",
            password_hash="test-only",
        )
        preferred = BookCategory(name="Preferred")
        other = BookCategory(name="Other")
        db.session.add_all([user, preferred, other])
        db.session.flush()
        user.category_preferences.extend([
            UserCategoryPreference(category=preferred, weight=2.0),
            UserCategoryPreference(category=other, weight=1.0),
        ])
        books = [
            Book(title="Preferred one", author="Author", is_available=True, categories=[preferred]),
            Book(title="Preferred two", author="Author", is_available=True, categories=[preferred]),
            Book(title="Other book", author="Author", is_available=True, categories=[other]),
        ]
        db.session.add_all(books)
        db.session.flush()

        def favor_heaviest_category(category_ids, *, weights, k):
            return [max(zip(category_ids, weights), key=lambda pair: pair[1])[0]]

        with (
            patch("app.services.recommendations.random", return_value=1.0),
            patch("app.services.recommendations.choices", side_effect=favor_heaviest_category),
            patch("app.services.recommendations.choice", side_effect=lambda pool: pool[0]),
        ):
            recommendations = create_starter_choices(user)
        db.session.flush()

        self.assertEqual(len(recommendations), 3)
        self.assertEqual(len({row.book_id for row in recommendations}), 3)
        self.assertEqual(recommendations[0].book_id, books[0].id)
        self.assertEqual(recommendations[0].recommendation_score, 2.0)
        self.assertEqual(
            {category.name for row in recommendations for category in row.book.categories},
            {"Preferred", "Other"},
        )

    def test_user_category_preferences_api_replaces_and_validates_preferences(self):
        user = User(
            name="Preference API user",
            email="preference-api@example.test",
            password_hash="test-only",
        )
        fantasy = BookCategory(name="Fantasy")
        mystery = BookCategory(name="Mystery")
        db.session.add_all([user, fantasy, mystery])
        db.session.commit()
        client = self.app.test_client()

        initial = client.get(f"/api/users/{user.id}/category-preferences")
        self.assertEqual(initial.status_code, 200)
        self.assertTrue(all(item["weight"] is None for item in initial.get_json()["categories"]))

        saved = client.post(
            f"/api/users/{user.id}/category-preferences",
            json={"preferences": [
                {"category_id": fantasy.id, "weight": 4},
                {"category_id": mystery.id, "weight": 2.5},
            ]},
        )
        self.assertEqual(saved.status_code, 200)
        weights = {
            item["name"]: item["weight"]
            for item in saved.get_json()["categories"]
        }
        self.assertEqual(weights, {"Fantasy": 4.0, "Mystery": 2.5})

        replaced = client.post(
            f"/api/users/{user.id}/category-preferences",
            json={"preferences": [{"category_id": fantasy.id, "weight": 1.5}]},
        )
        self.assertEqual(replaced.status_code, 200)
        replaced_weights = {
            item["name"]: item["weight"]
            for item in replaced.get_json()["categories"]
        }
        self.assertEqual(replaced_weights, {"Fantasy": 1.5, "Mystery": None})

        invalid = client.post(
            f"/api/users/{user.id}/category-preferences",
            json={"preferences": [{"category_id": mystery.id, "weight": 0}]},
        )
        self.assertEqual(invalid.status_code, 400)

    def test_user_children_exclude_only_books_used_by_that_user(self):
        user = User(
            name="Reader one",
            email="reader-one@example.test",
            password_hash="test-only",
        )
        other_user = User(
            name="Reader two",
            email="reader-two@example.test",
            password_hash="test-only",
        )
        parent_book = Book(title="Parent", author="Author", is_available=True)
        own_used_book = Book(title="Used", author="Author", is_available=True)
        other_user_book = Book(title="Other reader's", author="Author", is_available=True)
        fresh_book = Book(title="Fresh", author="Author", is_available=True)
        db.session.add_all([
            user,
            other_user,
            parent_book,
            own_used_book,
            other_user_book,
            fresh_book,
        ])
        db.session.flush()

        parent = BookProgress(
            user=user,
            book=parent_book,
            status=BookProgressStatus.COMPLETED,
        )
        own_used = BookProgress(
            user=user,
            book=own_used_book,
            status=BookProgressStatus.DISMISSED,
        )
        other_user_progress = BookProgress(
            user=other_user,
            book=other_user_book,
            status=BookProgressStatus.COMPLETED,
        )
        db.session.add_all([parent, own_used, other_user_progress])
        db.session.flush()

        children = create_hidden_children(parent)
        db.session.flush()

        self.assertEqual(
            {child.book_id for child in children},
            {other_user_book.id, fresh_book.id},
        )
        self.assertTrue(all(child.user_id == user.id for child in children))
        self.assertTrue(all(child.student_id is None for child in children))
        self.assertNotIn(own_used_book.id, {child.book_id for child in children})

    def test_student_children_require_unused_active_published_classroom_assignments(self):
        classroom = Classroom(name="Class one", classroom_code="class-one")
        other_classroom = Classroom(name="Class two", classroom_code="class-two")
        student = Student(name="Student", pin="1234", classroom=classroom)
        parent_book = Book(title="Parent", author="Author", is_available=True)
        db.session.add_all([classroom, other_classroom, student, parent_book])
        db.session.flush()
        parent = BookProgress(
            student=student,
            book=parent_book,
            status=BookProgressStatus.COMPLETED,
        )
        db.session.add(parent)

        def assign_book(title, *, assigned_classroom, active=True, published=True, has_test=True):
            book = Book(title=title, author="Author", is_available=True)
            test_set = BookTestSet(
                book=book,
                name=f"{title} tests",
                visibility=TestSetVisibility.PUBLIC,
                is_published=published,
            )
            assignment = ClassroomBookAssignment(
                classroom=assigned_classroom,
                test_set=test_set,
                is_active=active,
            )
            db.session.add_all([book, test_set, assignment])
            if has_test:
                db.session.add(BookTest(
                    test_set=test_set,
                    position=0,
                    placement=TestPlacement.END_OF_BOOK,
                ))
            return book

        valid_book = assign_book(
            "Valid",
            assigned_classroom=classroom,
        )
        used_book = assign_book(
            "Already used",
            assigned_classroom=classroom,
        )
        assign_book("Inactive", assigned_classroom=classroom, active=False)
        assign_book("Unpublished", assigned_classroom=classroom, published=False)
        assign_book("No test", assigned_classroom=classroom, has_test=False)
        assign_book("Other class", assigned_classroom=other_classroom)
        unassigned_book = Book(
            title="Unassigned",
            author="Author",
            is_available=True,
        )
        db.session.add(unassigned_book)
        db.session.add(BookProgress(
            student=student,
            book=used_book,
            status=BookProgressStatus.COMPLETED,
        ))
        db.session.flush()

        children = create_hidden_children(parent)
        db.session.flush()
        repeated = create_hidden_children(parent)

        self.assertEqual({child.book_id for child in children}, {valid_book.id})
        self.assertEqual(
            {child.id for child in repeated},
            {child.id for child in children},
        )
        self.assertTrue(all(child.student_id == student.id for child in children))
        self.assertTrue(all(child.user_id is None for child in children))

    def test_student_starter_choices_are_assignment_scoped_and_select_once(self):
        classroom = Classroom(name="Class", classroom_code="starter-class")
        other_classroom = Classroom(name="Other class", classroom_code="other-starter")
        student = Student(name="Student", pin="1234", classroom=classroom)
        db.session.add_all([classroom, other_classroom, student])
        db.session.flush()

        def assign_book(title, *, assigned_classroom, active=True, published=True,
                        has_test=True, available=True):
            book = Book(title=title, author="Author", is_available=available)
            test_set = BookTestSet(
                book=book,
                name=f"{title} tests",
                visibility=TestSetVisibility.PUBLIC,
                is_published=published,
            )
            assignment = ClassroomBookAssignment(
                classroom=assigned_classroom,
                test_set=test_set,
                is_active=active,
            )
            db.session.add_all([book, test_set, assignment])
            if has_test:
                db.session.add(BookTest(
                    test_set=test_set,
                    position=0,
                    placement=TestPlacement.END_OF_BOOK,
                ))
            return book

        valid_books = [
            assign_book(f"Valid {index}", assigned_classroom=classroom)
            for index in range(6)
        ]
        assign_book("Inactive", assigned_classroom=classroom, active=False)
        assign_book("Unpublished", assigned_classroom=classroom, published=False)
        assign_book("No test", assigned_classroom=classroom, has_test=False)
        assign_book("Unavailable", assigned_classroom=classroom, available=False)
        assign_book("Other class", assigned_classroom=other_classroom)
        db.session.add(Book(
            title="Unassigned",
            author="Author",
            is_available=True,
        ))
        db.session.flush()

        choices = create_student_starter_choices(student)
        db.session.flush()
        repeated = create_student_starter_choices(student)

        self.assertEqual(len(choices), 4)
        self.assertEqual({row.id for row in repeated}, {row.id for row in choices})
        self.assertTrue(all(row.status == BookProgressStatus.STARTER_CHOICE for row in choices))
        self.assertTrue({row.book_id for row in choices}.issubset(
            {book.id for book in valid_books}
        ))

        selected = choices[0]
        select_student_starter(student, selected)
        self.assertEqual(selected.status, BookProgressStatus.AVAILABLE)
        self.assertIs(select_student_starter(student, selected), selected)
        self.assertTrue(all(
            row.status == BookProgressStatus.DISMISSED
            for row in choices
            if row.id != selected.id
        ))

    def test_student_book_map_api_selects_and_starts_assigned_book(self):
        classroom = Classroom(name="API class", classroom_code="api-class")
        student = Student(name="Student", pin="2345", classroom=classroom)
        book = Book(title="Assigned book", author="Author", is_available=True)
        test_set = BookTestSet(
            book=book,
            name="Assigned tests",
            visibility=TestSetVisibility.PUBLIC,
            is_published=True,
        )
        test = BookTest(
            test_set=test_set,
            position=0,
            placement=TestPlacement.END_OF_BOOK,
        )
        assignment = ClassroomBookAssignment(
            classroom=classroom,
            test_set=test_set,
            is_active=True,
        )
        db.session.add_all([classroom, student, book, test_set, test, assignment])
        db.session.commit()

        client = self.app.test_client()
        empty_map = client.get(f"/api/student/{student.id}/book-map")
        self.assertEqual(empty_map.get_json()["book_map"], [])
        self.assertEqual(
            BookProgress.query.filter_by(student_id=student.id).count(),
            0,
        )
        map_response = client.post(f"/api/student/{student.id}/book-map")
        self.assertEqual(map_response.status_code, 200)
        initial_map = map_response.get_json()["book_map"]
        self.assertEqual(len(initial_map), 1)
        progress_id = initial_map[0]["progress_id"]
        self.assertEqual(
            initial_map[0]["status"],
            BookProgressStatus.STARTER_CHOICE.value,
        )
        self.assertEqual(
            initial_map[0]["classroom_assignments"][0]["id"],
            assignment.id,
        )

        select_response = client.post(
            f"/api/student/{student.id}/starter-choices/{progress_id}/select"
        )
        self.assertEqual(select_response.status_code, 200)
        self.assertEqual(
            select_response.get_json()["status"],
            BookProgressStatus.AVAILABLE.value,
        )

        start_response = client.post(
            f"/api/student/book-progress/{progress_id}/start",
            json={"assignment_id": initial_map[0]["classroom_assignments"][0]["id"]},
        )
        self.assertEqual(start_response.status_code, 200)
        self.assertEqual(
            start_response.get_json()["progress_status"],
            BookProgressStatus.IN_PROGRESS.value,
        )
        self.assertIsNotNone(start_response.get_json()["test_set_attempt_id"])

    def test_user_book_map_api_selects_finishes_and_reveals_branch(self):
        user = User(
            name="API user",
            email="api-user@example.test",
            password_hash="test-only",
        )
        books = [
            Book(title=f"User book {index}", author="Author", is_available=True)
            for index in range(5)
        ]
        db.session.add_all([user, *books])
        db.session.commit()

        client = self.app.test_client()
        empty_map = client.get(f"/api/users/{user.id}/book-map")
        self.assertEqual(empty_map.get_json()["book_map"], [])
        self.assertEqual(BookProgress.query.filter_by(user_id=user.id).count(), 0)
        map_response = client.post(f"/api/users/{user.id}/book-map")
        self.assertEqual(map_response.status_code, 200)
        initial_map = map_response.get_json()["book_map"]
        self.assertEqual(len(initial_map), 4)
        selected = initial_map[0]

        select_response = client.post(
            f"/api/users/{user.id}/starter-choices/{selected['progress_id']}/select"
        )
        self.assertEqual(select_response.status_code, 200)
        self.assertEqual(
            select_response.get_json()["status"],
            BookProgressStatus.IN_PROGRESS.value,
        )

        finish_response = client.post(
            f"/api/users/{user.id}/book-progress/{selected['progress_id']}/finish"
        )
        self.assertEqual(finish_response.status_code, 200)
        self.assertEqual(
            finish_response.get_json()["status"],
            BookProgressStatus.COMPLETED.value,
        )
        self.assertEqual(len(finish_response.get_json()["available_child_ids"]), 1)

        final_map = client.get(f"/api/users/{user.id}/book-map").get_json()["book_map"]
        self.assertEqual(len(final_map), 5)
        child = next(row for row in final_map if row["parent_progress_id"] is not None)
        self.assertEqual(child["status"], BookProgressStatus.AVAILABLE.value)
        self.assertEqual(child["parent_progress_id"], selected["progress_id"])

        child_start = client.post(
            f"/api/users/{user.id}/book-progress/{child['progress_id']}/start"
        )
        self.assertEqual(child_start.status_code, 200)
        self.assertEqual(
            child_start.get_json()["status"],
            BookProgressStatus.IN_PROGRESS.value,
        )
        child_finish = client.post(
            f"/api/users/{user.id}/book-progress/{child['progress_id']}/finish"
        )
        self.assertEqual(child_finish.status_code, 200)
        self.assertEqual(
            child_finish.get_json()["status"],
            BookProgressStatus.COMPLETED.value,
        )