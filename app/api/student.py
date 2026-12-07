from flask import jsonify, request

from . import api
from .. import db
from ..models import (
    BookCategory,
    BookProgress,
    BookProgressStatus,
    BookTest,
    BookTestQuestion,
    BookTestSet,
    BookTestSetAttempt,
    ClassroomBookAssignment,
    QuestionResponse,
    QuestionResponseStatus,
    Student,
    TestAttempt,
    TestAttemptStatus,
    User,
    UserCategoryPreference,
)
from ..services.assessments import (
    complete_student_test_attempt,
    save_student_response,
    skip_student_question,
    start_student_test_attempt,
    start_student_test_set_attempt,
)
from ..services.recommendations import (
    create_starter_choices,
    create_student_starter_choices,
    select_student_starter,
)
from ..services.progression import (
    finalize_student_test_set,
    finish_regular_user_book,
    select_starter,
    start_regular_user_book,
    finish_student_book as finish_student_book_service,
    start_student_book,
)


def _student_assignment_options(student, progress):
    assignments = ClassroomBookAssignment.query.join(
        BookTestSet,
        ClassroomBookAssignment.test_set_id == BookTestSet.id,
    ).filter(
        ClassroomBookAssignment.classroom_id == student.classroom_id,
        ClassroomBookAssignment.is_active.is_(True),
        BookTestSet.book_id == progress.book_id,
        BookTestSet.is_published.is_(True),
        BookTestSet.tests.any(),
    ).all()

    options = []
    for assignment in assignments:
        latest_attempt = BookTestSetAttempt.query.filter_by(
            classroom_assignment_id=assignment.id,
            student_id=student.id,
        ).order_by(BookTestSetAttempt.attempt_number.desc()).first()
        options.append({
            "id": assignment.id,
            "test_set_id": assignment.test_set_id,
            "test_set_name": assignment.test_set.name,
            "set_attempt_id": (
                latest_attempt.id
                if latest_attempt is not None and latest_attempt.completed_at is None
                else None
            ),
        })
    return options


def _user_preference_payload(user):
    weights = {
        preference.category_id: preference.weight
        for preference in user.category_preferences
    }
    categories = BookCategory.query.order_by(BookCategory.name).all()
    return [
        {
            "category_id": category.id,
            "name": category.name,
            "weight": weights.get(category.id),
        }
        for category in categories
    ]


@api.get("/users/<int:user_id>/category-preferences")
def get_user_category_preferences_endpoint(user_id):
    user = db.get_or_404(User, user_id)
    return jsonify(user_id=user.id, categories=_user_preference_payload(user))


@api.post("/users/<int:user_id>/category-preferences")
def set_user_category_preferences_endpoint(user_id):
    user = db.get_or_404(User, user_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="A JSON object is required"), 400
    preferences = data.get("preferences")
    if not isinstance(preferences, list):
        return jsonify(error="preferences must be a list"), 400

    weights = {}
    for preference in preferences:
        if not isinstance(preference, dict):
            return jsonify(error="Each preference must be an object"), 400
        category_id = preference.get("category_id")
        weight = preference.get("weight")
        if type(category_id) is not int:
            return jsonify(error="category_id must be an integer"), 400
        if category_id in weights:
            return jsonify(error="A category may only be selected once"), 400
        if type(weight) not in (int, float) or not 0 < weight <= 5:
            return jsonify(error="weight must be greater than 0 and at most 5"), 400
        weights[category_id] = float(weight)

    categories = (
        BookCategory.query.filter(BookCategory.id.in_(weights)).all()
        if weights
        else []
    )
    if len(categories) != len(weights):
        return jsonify(error="One or more categories do not exist"), 400

    existing = {preference.category_id: preference for preference in user.category_preferences}
    for category_id, preference in existing.items():
        if category_id not in weights:
            db.session.delete(preference)
    for category_id, weight in weights.items():
        if category_id in existing:
            existing[category_id].weight = weight
        else:
            db.session.add(UserCategoryPreference(
                user_id=user.id,
                category_id=category_id,
                weight=weight,
            ))

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify(user_id=user.id, categories=_user_preference_payload(user))


@api.post("/users/<int:user_id>/book-map")
def initialize_user_book_map_endpoint(user_id):
    user = db.get_or_404(User, user_id)
    progress_rows = BookProgress.query.filter_by(user_id=user.id).all()

    try:
        if not progress_rows:
            progress_rows = create_starter_choices(user)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        user_id=user.id,
        book_map=[
            {
                "progress_id": progress.id,
                "parent_progress_id": progress.parent_progress_id,
                "status": progress.status.value,
                "recommendation_score": progress.recommendation_score,
                "recommendation_reason": progress.recommendation_reason,
                "book": {
                    "id": progress.book.id,
                    "title": progress.book.title,
                    "author": progress.book.author,
                },
            }
            for progress in progress_rows
        ],
    )


@api.get("/users/<int:user_id>/book-map")
def get_user_book_map_endpoint(user_id):
    user = db.get_or_404(User, user_id)
    progress_rows = BookProgress.query.filter_by(user_id=user.id).all()
    return jsonify(
        user_id=user.id,
        book_map=[
            {
                "progress_id": progress.id,
                "parent_progress_id": progress.parent_progress_id,
                "status": progress.status.value,
                "recommendation_score": progress.recommendation_score,
                "recommendation_reason": progress.recommendation_reason,
                "book": {
                    "id": progress.book.id,
                    "title": progress.book.title,
                    "author": progress.book.author,
                },
            }
            for progress in progress_rows
        ],
    )


@api.post("/users/<int:user_id>/starter-choices/<int:progress_id>/select")
def select_user_starter_endpoint(user_id, progress_id):
    user = db.get_or_404(User, user_id)
    progress = db.get_or_404(BookProgress, progress_id)

    try:
        selected = select_starter(user, progress)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(user_id=user.id, progress_id=selected.id, status=selected.status.value)


@api.post("/users/<int:user_id>/book-progress/<int:progress_id>/start")
def start_user_book_endpoint(user_id, progress_id):
    user = db.get_or_404(User, user_id)
    progress = db.get_or_404(BookProgress, progress_id)
    if progress.user_id != user.id:
        return jsonify(error="This book progress belongs to another user"), 400

    try:
        start_regular_user_book(progress)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(user_id=user.id, progress_id=progress.id, status=progress.status.value)


@api.post("/users/<int:user_id>/book-progress/<int:progress_id>/finish")
def finish_user_book_endpoint(user_id, progress_id):
    user = db.get_or_404(User, user_id)
    progress = db.get_or_404(BookProgress, progress_id)
    if progress.user_id != user.id:
        return jsonify(error="This book progress belongs to another user"), 400

    try:
        finish_regular_user_book(progress)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        user_id=user.id,
        progress_id=progress.id,
        status=progress.status.value,
        available_child_ids=[
            child.id
            for child in progress.children
            if child.status == BookProgressStatus.AVAILABLE
        ],
    )


@api.post("/student/<int:student_id>/book-map")
def initialize_student_book_map_endpoint(student_id):
    student = db.get_or_404(Student, student_id)
    progress_rows = BookProgress.query.filter_by(student_id=student.id).all()

    try:
        if not progress_rows:
            progress_rows = create_student_starter_choices(student)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        student_id=student.id,
        book_map=[
            {
                "progress_id": progress.id,
                "parent_progress_id": progress.parent_progress_id,
                "status": progress.status.value,
                "recommendation_score": progress.recommendation_score,
                "recommendation_reason": progress.recommendation_reason,
                "book": {
                    "id": progress.book.id,
                    "title": progress.book.title,
                    "author": progress.book.author,
                },
                "classroom_assignments": _student_assignment_options(student, progress),
            }
            for progress in progress_rows
        ],
    )


@api.get("/student/<int:student_id>/book-map")
def get_student_book_map_endpoint(student_id):
    student = db.get_or_404(Student, student_id)
    progress_rows = BookProgress.query.filter_by(student_id=student.id).all()
    return jsonify(
        student_id=student.id,
        book_map=[
            {
                "progress_id": progress.id,
                "parent_progress_id": progress.parent_progress_id,
                "status": progress.status.value,
                "recommendation_score": progress.recommendation_score,
                "recommendation_reason": progress.recommendation_reason,
                "book": {
                    "id": progress.book.id,
                    "title": progress.book.title,
                    "author": progress.book.author,
                },
                "classroom_assignments": _student_assignment_options(student, progress),
            }
            for progress in progress_rows
        ],
    )


@api.post("/student/<int:student_id>/starter-choices/<int:progress_id>/select")
def select_student_starter_endpoint(student_id, progress_id):
    student = db.get_or_404(Student, student_id)
    progress = db.get_or_404(BookProgress, progress_id)

    try:
        selected = select_student_starter(student, progress)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        student_id=student.id,
        progress_id=selected.id,
        status=selected.status.value,
    )


@api.post("/student/book-progress/<int:progress_id>/start")
def start_student_book_endpoint(progress_id):
    progress = db.get_or_404(BookProgress, progress_id)

    data = request.get_json(silent=True) or {}
    assignment_id = data.get("assignment_id")
    if type(assignment_id) is not int:
        return jsonify(error="assignment_id is required"), 400

    assignment = db.get_or_404(ClassroomBookAssignment, assignment_id)

    try:
        if progress.status == BookProgressStatus.AVAILABLE:
            start_student_book(progress)

        set_attempt = start_student_test_set_attempt(progress, assignment)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        progress_id=progress.id,
        progress_status=progress.status.value,
        test_set_attempt_id=set_attempt.id,
        attempt_number=set_attempt.attempt_number,
    )


@api.get("/student/test-set-attempts/<int:set_attempt_id>/tests")
def get_student_test_set_tests_endpoint(set_attempt_id):
    set_attempt = db.get_or_404(BookTestSetAttempt, set_attempt_id)
    if set_attempt.student_id is None:
        return jsonify(error="This is not a classroom student test-set attempt"), 400

    assignment = db.get_or_404(
        ClassroomBookAssignment,
        set_attempt.classroom_assignment_id,
    )
    existing_attempts = {
        attempt.test_id: attempt
        for attempt in set_attempt.test_attempts
    }

    return jsonify(
        student_id=set_attempt.student_id,
        set_attempt_id=set_attempt.id,
        attempt_number=set_attempt.attempt_number,
        book_title=assignment.book.title,
        test_set_name=assignment.test_set.name,
        passed=set_attempt.passed,
        completed=set_attempt.completed_at is not None,
        needs_review=any(
            response.status == QuestionResponseStatus.NEEDS_REVIEW
            for attempt in existing_attempts.values()
            for response in attempt.responses
        ),
        tests=[
            {
                "test_id": test.id,
                "position": test.position,
                "placement": test.placement.value,
                "start_char_index": test.start_char_index,
                "test_attempt_id": (
                    existing_attempts[test.id].id
                    if test.id in existing_attempts
                    else None
                ),
                "status": (
                    existing_attempts[test.id].status.value
                    if test.id in existing_attempts
                    else None
                ),
            }
            for test in assignment.test_set.tests
        ],
    )


@api.post("/student/test-set-attempts/<int:set_attempt_id>/tests/<int:test_id>/start")
def start_student_test_attempt_endpoint(set_attempt_id, test_id):
    set_attempt = db.get_or_404(BookTestSetAttempt, set_attempt_id)
    assignment = db.get_or_404(
        ClassroomBookAssignment,
        set_attempt.classroom_assignment_id
    )
    test = db.get_or_404(BookTest, test_id)

    try:
        test_attempt = start_student_test_attempt(set_attempt, assignment, test)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        test_attempt_id=test_attempt.id,
        test_id=test_attempt.test_id,
        status=test_attempt.status.value,
        test_set_attempt_id=set_attempt.id,
    )


@api.get("/student/test-attempts/<int:test_attempt_id>")
def get_student_test_attempt_endpoint(test_attempt_id):
    attempt = db.get_or_404(TestAttempt, test_attempt_id)
    if attempt.student_id is None or attempt.book_test_set_attempt_id is None:
        return jsonify(error="This is not a classroom student test attempt"), 400
    if attempt.status != TestAttemptStatus.IN_PROGRESS:
        return jsonify(error="This test attempt is not in progress"), 409

    questions = []
    for question in attempt.test.questions:
        response = QuestionResponse.query.filter_by(
            attempt_id=attempt.id,
            question_id=question.id,
        ).first()
        questions.append({
            "id": question.id,
            "position": question.position,
            "first_question_type": question.first_question_type.value,
            "soundbite_audio_url": question.soundbite_audio_url,
            "main_question": question.main_question,
            "secondary_question": question.secondary_question,
            "answer_type": question.question_answer_type.value,
            "points_possible": question.points_possible,
            "options": [
                {"id": option.id, "text": option.text}
                for option in question.options
            ],
            "response": None if response is None else {
                "status": response.status.value,
                "selected_option_ids": [
                    option.id for option in response.selected_options
                ],
                "free_text_answer": response.free_text_answer,
                "audio_url": response.audio_url,
            },
        })

    return jsonify(
        test_attempt_id=attempt.id,
        test_id=attempt.test_id,
        student_id=attempt.student_id,
        test_set_attempt_id=attempt.book_test_set_attempt_id,
        status=attempt.status.value,
        questions=questions,
    )


@api.post("/student/test-attempts/<int:test_attempt_id>/questions/<int:question_id>/response")
def save_student_question_response_endpoint(test_attempt_id, question_id):
    attempt = db.get_or_404(TestAttempt, test_attempt_id)
    question = db.get_or_404(BookTestQuestion, question_id)
    if attempt.student_id is None or attempt.book_test_set_attempt_id is None:
        return jsonify(error="This is not a classroom student test attempt"), 400

    data = request.get_json(silent=True) or {}
    try:
        if data.get("skip") is True:
            response = skip_student_question(attempt, question)
        else:
            response = save_student_response(
                attempt,
                question,
                option_ids=data.get("option_ids"),
                free_text_answer=data.get("free_text_answer"),
                audio_url=data.get("audio_url"),
            )
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        question_id=response.question_id,
        status=response.status.value,
        points_awarded=response.points_awarded,
    )


@api.post("/student/test-attempts/<int:test_attempt_id>/complete")
def complete_student_test_attempt_endpoint(test_attempt_id):
    attempt = db.get_or_404(TestAttempt, test_attempt_id)
    if attempt.student_id is None or attempt.book_test_set_attempt_id is None:
        return jsonify(error="This is not a classroom student test attempt"), 400

    set_attempt = attempt.book_test_set_attempt
    assignment = db.get_or_404(
        ClassroomBookAssignment,
        set_attempt.classroom_assignment_id
    )

    try:
        complete_student_test_attempt(attempt)
        progress = BookProgress.query.filter_by(
            student_id=attempt.student_id,
            book_id=assignment.book.id,
        ).first()
        if progress is None:
            raise ValueError("No book progress exists for this student and assignment.")

        passed = None
        if progress.status == BookProgressStatus.AWAITING_TEST:
            passed = finalize_student_test_set(set_attempt, assignment, progress)

        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        test_attempt_id=attempt.id,
        status=attempt.status.value,
        progress_status=progress.status.value,
        passed=passed,
    )


@api.post("/student/book-progress/<int:progress_id>/finish")
def finish_student_book_endpoint(progress_id):
    progress = db.get_or_404(BookProgress, progress_id)

    data = request.get_json(silent=True) or {}
    assignment_id = data.get("assignment_id")
    set_attempt_id = data.get("set_attempt_id")
    if type(assignment_id) is not int or type(set_attempt_id) is not int:
        return jsonify(error="assignment_id and set_attempt_id are required"), 400

    assignment = db.get_or_404(ClassroomBookAssignment, assignment_id)
    set_attempt = BookTestSetAttempt.query.filter_by(
        id=set_attempt_id,
        classroom_assignment_id=assignment.id,
        student_id=progress.student_id,
    ).first_or_404()

    try:
        finish_student_book_service(progress)
        passed = finalize_student_test_set(set_attempt, assignment, progress)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return jsonify(error=str(error)), 400

    return jsonify(
        progress_id=progress.id,
        progress_status=progress.status.value,
        test_set_attempt_id=set_attempt.id,
        passed=passed,
    )
