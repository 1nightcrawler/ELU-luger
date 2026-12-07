from flask import current_app
from .. import db
from ..models import (
    AnswerTypes,
    BookProgressStatus,
    BookTestQuestion,
    BookTestSetAttempt,
    QuestionOption,
    QuestionResponse,
    QuestionResponseStatus,
    TestAttempt,
    TestAttemptStatus,
)
from datetime import datetime, timezone
from math import isfinite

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


def _validate_attempt_question(attempt, question):
    if attempt.status != TestAttemptStatus.IN_PROGRESS:
        raise ValueError("Only an in-progress test attempt can be answered.")
    if question.book_test_id != attempt.test_id:
        raise ValueError("This question does not belong to the attempted test.")


def _get_or_create_question_response(attempt, question):
    response = QuestionResponse.query.filter_by(
        attempt_id=attempt.id,
        question_id=question.id,
    ).first()
    if response is None:
        response = QuestionResponse(attempt=attempt, question=question)
        db.session.add(response)
    return response


def save_student_response(
    attempt,
    question,
    *,
    option_ids=None,
    free_text_answer=None,
    audio_url=None,
):
    _validate_attempt_question(attempt, question)

    if option_ids is None:
        option_ids = []
    if not isinstance(option_ids, (list, tuple)):
        raise ValueError("option_ids must be a list of option IDs.")
    if any(type(option_id) is not int for option_id in option_ids):
        raise ValueError("Every option ID must be an integer.")
    if len(set(option_ids)) != len(option_ids):
        raise ValueError("An option may only be selected once.")

    options = []
    if option_ids:
        options = QuestionOption.query.filter(
            QuestionOption.question_id == question.id,
            QuestionOption.id.in_(option_ids),
        ).all()
        if len(options) != len(option_ids):
            raise ValueError("One or more selected options do not belong to this question.")

    answer_type = question.question_answer_type
    if answer_type == AnswerTypes.SINGLE_SELECT:
        if len(options) != 1:
            raise ValueError("Select exactly one option.")
        correct_ids = {option.id for option in question.options if option.is_correct}
        if len(correct_ids) != 1:
            raise ValueError("This single-select question must have one correct option.")
    elif answer_type == AnswerTypes.MULTI_SELECT:
        if not options:
            raise ValueError("Select at least one option, or skip the question.")
        if not any(option.is_correct for option in question.options):
            raise ValueError("This multi-select question has no correct options.")
    elif answer_type == AnswerTypes.FREE_ANSWER:
        if not isinstance(free_text_answer, str) or not free_text_answer.strip():
            raise ValueError("A non-empty free-text answer is required.")
    elif answer_type == AnswerTypes.SPEAKING:
        if not isinstance(audio_url, str) or not audio_url.strip():
            raise ValueError("An audio URL is required for a speaking answer.")
        if len(audio_url) > 500:
            raise ValueError("The audio URL must be 500 characters or fewer.")
    elif answer_type == AnswerTypes.DRAG_AND_DROP:
        if not options:
            raise ValueError("Select at least one option, or skip the question.")
    else:
        raise ValueError("Unsupported answer type.")

    response = _get_or_create_question_response(attempt, question)
    response.selected_options = options
    response.free_text_answer = None
    response.audio_url = None
    response.answered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    if answer_type == AnswerTypes.SINGLE_SELECT:
        if len(options) != 1:
            raise ValueError("Select exactly one option.")
        correct_ids = {option.id for option in question.options if option.is_correct}
        if len(correct_ids) != 1:
            raise ValueError("This single-select question must have one correct option.")
        is_correct = options[0].id in correct_ids
        response.status = QuestionResponseStatus.ANSWERED
        response.is_correct = is_correct
        response.points_awarded = question.points_possible if is_correct else 0.0
    elif answer_type == AnswerTypes.MULTI_SELECT:
        if not options:
            raise ValueError("Select at least one option, or skip the question.")
        correct_ids = {option.id for option in question.options if option.is_correct}
        if not correct_ids:
            raise ValueError("This multi-select question has no correct options.")
        is_correct = {option.id for option in options} == correct_ids
        response.status = QuestionResponseStatus.ANSWERED
        response.is_correct = is_correct
        response.points_awarded = question.points_possible if is_correct else 0.0
    elif answer_type == AnswerTypes.FREE_ANSWER:
        if not isinstance(free_text_answer, str) or not free_text_answer.strip():
            raise ValueError("A non-empty free-text answer is required.")
        response.free_text_answer = free_text_answer
        response.status = QuestionResponseStatus.NEEDS_REVIEW
        response.is_correct = None
        response.points_awarded = None
    elif answer_type == AnswerTypes.SPEAKING:
        if not isinstance(audio_url, str) or not audio_url.strip():
            raise ValueError("An audio URL is required for a speaking answer.")
        if len(audio_url) > 500:
            raise ValueError("The audio URL must be 500 characters or fewer.")
        response.audio_url = audio_url
        response.status = QuestionResponseStatus.NEEDS_REVIEW
        response.is_correct = None
        response.points_awarded = None
    elif answer_type == AnswerTypes.DRAG_AND_DROP:
        if not options:
            raise ValueError("Select at least one option, or skip the question.")
        # The current schema does not preserve drag order, so require teacher review.
        response.status = QuestionResponseStatus.NEEDS_REVIEW
        response.is_correct = None
        response.points_awarded = None
    else:
        raise ValueError("Unsupported answer type.")

    return response


def skip_student_question(attempt, question):
    _validate_attempt_question(attempt, question)
    response = _get_or_create_question_response(attempt, question)
    response.selected_options = []
    response.free_text_answer = None
    response.audio_url = None
    response.status = QuestionResponseStatus.SKIPPED
    response.is_correct = False
    response.points_awarded = 0.0
    response.answered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    return response


def complete_student_test_attempt(attempt):
    if attempt.status == TestAttemptStatus.COMPLETED:
        return attempt
    if attempt.status != TestAttemptStatus.IN_PROGRESS:
        raise ValueError("Only an in-progress test attempt can be completed.")

    required_question_ids = {question.id for question in attempt.test.questions}
    saved_responses = {response.question_id: response for response in attempt.responses}
    if set(saved_responses) != required_question_ids:
        raise ValueError("Answer or skip every question before completing the test.")
    if any(
        response.status == QuestionResponseStatus.NOT_ANSWERED
        for response in saved_responses.values()
    ):
        raise ValueError("Answer or skip every question before completing the test.")

    attempt.status = TestAttemptStatus.COMPLETED
    attempt.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    return attempt


def review_student_response(response, points_awarded):
    if response.status != QuestionResponseStatus.NEEDS_REVIEW:
        raise ValueError("Only a response awaiting review can be graded.")
    if isinstance(points_awarded, bool) or not isinstance(points_awarded, (int, float)):
        raise ValueError("Awarded points must be a number.")

    points_awarded = float(points_awarded)
    points_possible = float(response.question.points_possible)
    if not isfinite(points_awarded) or not 0 <= points_awarded <= points_possible:
        raise ValueError("Awarded points must be between zero and the possible points.")

    response.points_awarded = points_awarded
    response.is_correct = points_awarded == points_possible
    response.status = QuestionResponseStatus.ANSWERED
    return response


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
