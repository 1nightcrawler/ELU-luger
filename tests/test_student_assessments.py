import unittest

from app import create_app, db
from app.models import (
    Book,
    BookProgress,
    BookProgressStatus,
    BookTest,
    BookTestSet,
    Classroom,
    ClassroomBookAssignment,
    Student,
    TestAttempt,
    TestAttemptStatus,
    TestPlacement,
    TestSetVisibility,
)
from app.services.assessments import start_student_test_attempt, start_student_test_set_attempt


class StudentAssessmentServiceTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _make_student_assignment(self):
        classroom = Classroom(name="Class", classroom_code="class-test")
        student = Student(name="Reader", pin="1234", classroom=classroom)
        book = Book(title="Book", author="Author", is_available=True)
        test_set = BookTestSet(
            book=book,
            name="Book tests",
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
        progress = BookProgress(
            student=student,
            book=book,
            status=BookProgressStatus.IN_PROGRESS,
        )
        db.session.add_all([classroom, student, book, test_set, test, assignment, progress])
        db.session.flush()
        return student, book, test, assignment, progress

    def test_set_attempt_and_test_attempt_are_idempotently_reused(self):
        student, book, test, assignment, progress = self._make_student_assignment()

        set_attempt = start_student_test_set_attempt(progress, assignment)
        db.session.flush()
        repeated_set_attempt = start_student_test_set_attempt(progress, assignment)
        self.assertEqual(repeated_set_attempt.id, set_attempt.id)
        self.assertEqual(progress.status, BookProgressStatus.IN_PROGRESS)

        test_attempt = start_student_test_attempt(set_attempt, assignment, test)
        db.session.flush()
        repeated_test_attempt = start_student_test_attempt(
            set_attempt,
            assignment,
            test,
        )

        self.assertEqual(repeated_test_attempt.id, test_attempt.id)
        self.assertEqual(TestAttempt.query.count(), 1)
        self.assertEqual(test_attempt.student_id, student.id)
        self.assertEqual(test_attempt.book_test_set_attempt_id, set_attempt.id)
        self.assertEqual(test_attempt.status, TestAttemptStatus.IN_PROGRESS)

    def test_test_from_another_set_is_rejected(self):
        _, _, test, assignment, progress = self._make_student_assignment()
        set_attempt = start_student_test_set_attempt(progress, assignment)
        db.session.flush()

        other_book = Book(title="Other book", author="Author", is_available=True)
        other_set = BookTestSet(
            book=other_book,
            name="Other tests",
            visibility=TestSetVisibility.PUBLIC,
            is_published=True,
        )
        other_test = BookTest(
            test_set=other_set,
            position=0,
            placement=TestPlacement.END_OF_BOOK,
        )
        db.session.add_all([other_book, other_set, other_test])
        db.session.flush()

        with self.assertRaises(ValueError):
            start_student_test_attempt(set_attempt, assignment, other_test)
