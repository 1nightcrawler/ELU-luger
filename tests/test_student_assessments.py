import unittest
from datetime import datetime, timezone

from app import create_app, db
from app.models import (
    AnswerTypes,
    Book,
    BookProgress,
    BookProgressStatus,
    BookTest,
    BookTestQuestion,
    BookTestSet,
    Classroom,
    ClassroomBookAssignment,
    QuestionOption,
    QuestionResponseStatus,
    Student,
    TestAttempt,
    TestAttemptStatus,
    TestPlacement,
    TestSetVisibility,
)
from app.services.assessments import (
    complete_student_test_attempt,
    evaluate_test_set_attempt,
    review_student_response,
    save_student_response,
    start_student_test_attempt,
    start_student_test_set_attempt,
)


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
        question = BookTestQuestion(
            book_test=test,
            position=0,
            main_question="Which answer is correct?",
            question_answer_type=AnswerTypes.SINGLE_SELECT,
            points_possible=2.0,
        )
        correct_option = QuestionOption(
            question=question,
            position=0,
            text="Correct",
            is_correct=True,
        )
        wrong_option = QuestionOption(
            question=question,
            position=1,
            text="Incorrect",
            is_correct=False,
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
        db.session.add_all([
            classroom,
            student,
            book,
            test_set,
            test,
            question,
            correct_option,
            wrong_option,
            assignment,
            progress,
        ])
        db.session.flush()
        return (
            student,
            book,
            test,
            assignment,
            progress,
            question,
            correct_option,
            wrong_option,
        )

    def test_set_attempt_and_test_attempt_are_idempotently_reused(self):
        (
            student,
            _,
            test,
            assignment,
            progress,
            question,
            correct_option,
            wrong_option,
        ) = self._make_student_assignment()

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

        with self.assertRaises(ValueError):
            complete_student_test_attempt(test_attempt)

        wrong_response = save_student_response(
            test_attempt,
            question,
            option_ids=[wrong_option.id],
        )
        self.assertEqual(wrong_response.points_awarded, 0.0)

        correct_response = save_student_response(
            test_attempt,
            question,
            option_ids=[correct_option.id],
        )
        self.assertEqual(correct_response.points_awarded, 2.0)
        self.assertTrue(correct_response.is_correct)

        complete_student_test_attempt(test_attempt)
        self.assertEqual(test_attempt.status, TestAttemptStatus.COMPLETED)
        with self.assertRaises(ValueError):
            save_student_response(
                test_attempt,
                question,
                option_ids=[correct_option.id],
            )

    def test_retake_creates_a_fresh_full_set_attempt(self):
        _, _, _, assignment, progress, *_ = self._make_student_assignment()
        first = start_student_test_set_attempt(progress, assignment)
        db.session.flush()
        first.passed = False
        first.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        progress.status = BookProgressStatus.RETAKE_REQUIRED

        second = start_student_test_set_attempt(progress, assignment)
        db.session.flush()
        resumed = start_student_test_set_attempt(progress, assignment)

        self.assertNotEqual(second.id, first.id)
        self.assertEqual(second.attempt_number, first.attempt_number + 1)
        self.assertEqual(resumed.id, second.id)
        self.assertEqual(progress.status, BookProgressStatus.AWAITING_TEST)

    def test_free_text_answers_wait_for_review(self):
        (
            _,
            _,
            test,
            assignment,
            progress,
            question,
            _,
            _,
        ) = self._make_student_assignment()
        question.question_answer_type = AnswerTypes.FREE_ANSWER
        db.session.flush()

        set_attempt = start_student_test_set_attempt(progress, assignment)
        db.session.flush()
        test_attempt = start_student_test_attempt(set_attempt, assignment, test)
        db.session.flush()

        response = save_student_response(
            test_attempt,
            question,
            free_text_answer="A written response",
        )

        self.assertEqual(response.status, QuestionResponseStatus.NEEDS_REVIEW)
        self.assertIsNone(response.points_awarded)
        complete_student_test_attempt(test_attempt)
        self.assertEqual(test_attempt.status, TestAttemptStatus.COMPLETED)
        self.assertIsNone(evaluate_test_set_attempt(set_attempt, assignment))

        review_student_response(response, 2.0)
        self.assertEqual(response.status, QuestionResponseStatus.ANSWERED)
        self.assertEqual(response.points_awarded, 2.0)
        self.assertTrue(response.is_correct)
        self.assertTrue(evaluate_test_set_attempt(set_attempt, assignment))
        with self.assertRaises(ValueError):
            review_student_response(response, 3.0)

    def test_student_book_and_test_set_api_flow(self):
        (
            _,
            _,
            test,
            assignment,
            progress,
            question,
            correct_option,
            _,
        ) = self._make_student_assignment()
        progress.status = BookProgressStatus.AVAILABLE
        db.session.commit()

        client = self.app.test_client()
        start_response = client.post(
            f"/api/student/book-progress/{progress.id}/start",
            json={"assignment_id": assignment.id},
        )
        self.assertEqual(start_response.status_code, 200)
        set_attempt_id = start_response.get_json()["test_set_attempt_id"]

        test_list_response = client.get(
            f"/api/student/test-set-attempts/{set_attempt_id}/tests"
        )
        self.assertEqual(test_list_response.status_code, 200)
        self.assertEqual(
            test_list_response.get_json()["tests"][0]["test_id"],
            test.id,
        )
        self.assertIsNone(test_list_response.get_json()["tests"][0]["status"])

        test_start_response = client.post(
            f"/api/student/test-set-attempts/{set_attempt_id}/tests/{test.id}/start"
        )
        self.assertEqual(test_start_response.status_code, 200)
        test_attempt_id = test_start_response.get_json()["test_attempt_id"]
        test_list_after_start = client.get(
            f"/api/student/test-set-attempts/{set_attempt_id}/tests"
        ).get_json()
        self.assertEqual(
            test_list_after_start["tests"][0]["test_attempt_id"],
            test_attempt_id,
        )
        self.assertEqual(test_list_after_start["tests"][0]["status"], "IN_PROGRESS")

        presentation_response = client.get(
            f"/api/student/test-attempts/{test_attempt_id}"
        )
        self.assertEqual(presentation_response.status_code, 200)
        self.assertEqual(presentation_response.get_json()["student_id"], progress.student_id)
        self.assertEqual(
            presentation_response.get_json()["test_set_attempt_id"],
            set_attempt_id,
        )
        presented_options = presentation_response.get_json()["questions"][0]["options"]
        self.assertTrue(presented_options)
        self.assertNotIn("is_correct", presented_options[0])

        answer_response = client.post(
            f"/api/student/test-attempts/{test_attempt_id}/questions/{question.id}/response",
            json={"option_ids": [correct_option.id]},
        )
        self.assertEqual(answer_response.status_code, 200)

        complete_response = client.post(
            f"/api/student/test-attempts/{test_attempt_id}/complete"
        )
        self.assertEqual(complete_response.status_code, 200)
        self.assertIsNone(complete_response.get_json()["passed"])

        finish_response = client.post(
            f"/api/student/book-progress/{progress.id}/finish",
            json={
                "assignment_id": assignment.id,
                "set_attempt_id": set_attempt_id,
            },
        )
        self.assertEqual(finish_response.status_code, 200)
        self.assertTrue(finish_response.get_json()["passed"])
        self.assertEqual(
            finish_response.get_json()["progress_status"],
            BookProgressStatus.COMPLETED.value,
        )
        completed_test_list = client.get(
            f"/api/student/test-set-attempts/{set_attempt_id}/tests"
        ).get_json()
        self.assertTrue(completed_test_list["completed"])
        self.assertTrue(completed_test_list["passed"])

    def test_test_from_another_set_is_rejected(self):
        _, _, test, assignment, progress, *_ = self._make_student_assignment()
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
