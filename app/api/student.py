from flask import jsonify, request

from . import api
from .. import db
from ..models import BookProgress, BookProgressStatus, BookTest, BookTestSetAttempt, ClassroomBookAssignment
from ..services.assessments import start_student_test_attempt, start_student_test_set_attempt
from ..services.progression import finalize_student_test_set, finish_student_book as finish_student_book_service, start_student_book


@api.post("/student/book-progress/<int:progress_id>/start")
def start_student_book_endpoint(progress_id):
    progress = BookProgress.query.get_or_404(progress_id)

    data = request.get_json(silent=True) or {}
    assignment_id = data.get("assignment_id")
    if type(assignment_id) is not int:
        return jsonify(error="assignment_id is required"), 400

    assignment = ClassroomBookAssignment.query.get_or_404(assignment_id)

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


@api.post("/student/test-set-attempts/<int:set_attempt_id>/tests/<int:test_id>/start")
def start_student_test_attempt_endpoint(set_attempt_id, test_id):
    set_attempt = BookTestSetAttempt.query.get_or_404(set_attempt_id)
    assignment = ClassroomBookAssignment.query.get_or_404(
        set_attempt.classroom_assignment_id
    )
    test = BookTest.query.get_or_404(test_id)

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


@api.post("/student/book-progress/<int:progress_id>/finish")
def finish_student_book_endpoint(progress_id):
    progress = BookProgress.query.get_or_404(progress_id)

    data = request.get_json(silent=True) or {}
    assignment_id = data.get("assignment_id")
    set_attempt_id = data.get("set_attempt_id")
    if type(assignment_id) is not int or type(set_attempt_id) is not int:
        return jsonify(error="assignment_id and set_attempt_id are required"), 400

    assignment = ClassroomBookAssignment.query.get_or_404(assignment_id)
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
