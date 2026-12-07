from flask import current_app
from .. import db
from ..models import (
    BookProgressStatus,
    BookTestSetAttempt,
    QuestionResponseStatus,
    TestAttempt,
    TestAttemptStatus,
)
from datetime import datetime, timezone

def start_student_test_set_attempt(progress, assignment):
    if progress.student_id is None or progress.student is None:
        raise ValueError("This progress row does not belong to a student.")

    student = progress.student

    if assignment.book.id != progress.book_id:
        raise ValueError("This assignment is for a different book.")
    if assignment.classroom_id != student.classroom_id:
        raise ValueError("This assignment belongs to a different classroom.")
    if not assignment.is_active or not assignment.test_set.is_published:
        raise ValueError("This classroom assignment is not available.")
    if not assignment.test_set.tests:
        raise ValueError("The assigned test set has no tests.")

    if progress.status not in {
        BookProgressStatus.IN_PROGRESS,
        BookProgressStatus.AWAITING_TEST,
        BookProgressStatus.RETAKE_REQUIRED,
    }:
        raise ValueError("The student is not ready to take this test set.")

    latest = (
        BookTestSetAttempt.query
        .filter_by(
            classroom_assignment_id=assignment.id,
            student_id=student.id,
        )
        .order_by(BookTestSetAttempt.attempt_number.desc())
        .first()
    )

    # Resume the same full-set attempt if it is unfinished.
    if latest is not None and latest.completed_at is None:
        if progress.status == BookProgressStatus.RETAKE_REQUIRED:
            progress.status = BookProgressStatus.AWAITING_TEST
        return latest

    last_number = (
        db.session.query(db.func.max(BookTestSetAttempt.attempt_number))
        .filter_by(
            classroom_assignment_id=assignment.id,
            student_id=student.id,
        )
        .scalar()
        or 0
    )

    set_attempt = BookTestSetAttempt(
        classroom_assignment_id=assignment.id,
        student_id=student.id,
        attempt_number=last_number + 1,
    )
    db.session.add(set_attempt)
    if progress.status == BookProgressStatus.RETAKE_REQUIRED:
        progress.status = BookProgressStatus.AWAITING_TEST

    return set_attempt


def start_student_test_attempt(set_attempt, assignment, test):
    if set_attempt.id is None:
        raise ValueError("Save the test-set attempt before starting a test.")
    if set_attempt.classroom_assignment_id != assignment.id:
        raise ValueError("Attempt and assignment do not match.")
    if test.test_set_id != assignment.test_set_id:
        raise ValueError("This test does not belong to the assigned test set.")
    if set_attempt.completed_at is not None or set_attempt.passed is not None:
        raise ValueError("This test-set attempt is already complete.")

    existing = TestAttempt.query.filter_by(
        book_test_set_attempt_id=set_attempt.id,
        test_id=test.id,
    ).first()
    if existing is not None:
        # An interrupted test may be resumed within the same set attempt.
        if existing.status == TestAttemptStatus.ABANDONED:
            existing.status = TestAttemptStatus.IN_PROGRESS
        return existing

    test_attempt = TestAttempt(
        test_id=test.id,
        classroom_assignment_id=assignment.id,
        student_id=set_attempt.student_id,
        book_test_set_attempt=set_attempt,
    )
    db.session.add(test_attempt)
    return test_attempt


# Calculates if students test attempt has passed or not
def passed_test_set(total_awarded: float, total_possible: float, assignment) -> bool:
    if total_possible <= 0:
        return False

    threshold = assignment.unlock_threshold_percent
    if threshold is None:
        threshold = current_app.config["STUDENT_PASS_PERCENT_DEFAULT"]

    return 100 * total_awarded / total_possible >= threshold

# Checks that every test in a set is completed, totals points and checks if passed test set in an attempt
def evaluate_test_set_attempt(set_attempt, assignment):
    required_test_ids = {test.id for test in assignment.test_set.tests}
    completed_attempts = [
        attempt
        for attempt in set_attempt.test_attempts
        if attempt.status == TestAttemptStatus.COMPLETED
    ]
    completed_test_ids = {attempt.test_id for attempt in completed_attempts}

    #Doesnt evaluate if any test in set is incomplete.
    if completed_test_ids != required_test_ids:
        return None

    # User responses to questions in an attempt
    responses = [
        response
        for attempt in completed_attempts
        for response in attempt.responses
    ]

    # If any question response needs teacher review, doesn't evaluate attempt.
    if any(r.status == QuestionResponseStatus.NEEDS_REVIEW for r in responses):
        return None

    #Points possible for a test
    total_possible = sum(
        question.points_possible
        for test in assignment.test_set.tests
        for question in test.questions
    )

    #Points awarded for each response
    total_awarded = sum(response.points_awarded or 0 for response in responses)

    set_attempt.total_possible = total_possible
    set_attempt.total_awarded = total_awarded

    #Evaluates if test set was passed
    set_attempt.passed = passed_test_set(
        total_awarded,
        total_possible,
        assignment
    )
    set_attempt.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)

    return set_attempt.passed
