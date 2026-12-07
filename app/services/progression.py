from datetime import datetime, timezone
from ..models import BookProgressStatus, BookProgress
from .assessments import evaluate_test_set_attempt
from .recommendations import create_hidden_children

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

# Reveals discoverable books from a node book
def reveal_saved_children(parent_progress):
    now = _utcnow()

    for child in parent_progress.children:
        if child.status == BookProgressStatus.HIDDEN:
            child.status = BookProgressStatus.AVAILABLE
            child.revealed_at = now

#Starter book selection
def select_starter(user, selected_progress):
    if selected_progress.user_id != user.id:
        raise ValueError("This starter choice belongs to another user.")

    if selected_progress.parent_progress_id is not None:
        raise ValueError("A starter choice must be a root node.")

    # Make a repeated selection request harmless.
    if selected_progress.status == BookProgressStatus.IN_PROGRESS:
        return selected_progress

    if selected_progress.status != BookProgressStatus.STARTER_CHOICE:
        raise ValueError("This row is not an available starter choice.")

    choices = BookProgress.query.filter_by(
        user_id=user.id,
        parent_progress_id=None,
        status=BookProgressStatus.STARTER_CHOICE,
    ).all()

    if not any(choice.id == selected_progress.id for choice in choices):
        raise ValueError("That row is not one of this user's current starter choices.")

    for choice in choices:
        choice.status = (
            BookProgressStatus.IN_PROGRESS
            if choice.id == selected_progress.id
            else BookProgressStatus.DISMISSED
        )

    return selected_progress

def start_student_book(progress):
    if progress.student_id is None:
        raise ValueError("This progress row does not belong to a student.")

    if progress.status == BookProgressStatus.IN_PROGRESS:
        return progress

    if progress.status != BookProgressStatus.AVAILABLE:
        raise ValueError("Only an available student book can be started.")

    progress.status = BookProgressStatus.IN_PROGRESS
    return progress


# Sets user book progress to complete and reveals books from parent node
def start_regular_user_book(progress):
    if progress.user_id is None:
        raise ValueError("This progress row does not belong to a regular user.")

    if progress.status == BookProgressStatus.IN_PROGRESS:
        return progress
    if progress.status != BookProgressStatus.AVAILABLE:
        raise ValueError("Only an available user book can be started.")

    progress.status = BookProgressStatus.IN_PROGRESS
    return progress


def finish_regular_user_book(progress):
    if progress.user_id is None:
        raise ValueError("This progress row does not belong to a regular user.")

    #Prevent new reveals if book is reread
    if progress.status == BookProgressStatus.COMPLETED:
        return

    if progress.status != BookProgressStatus.IN_PROGRESS:
        raise ValueError("Only an in-progress book can be finished")

    progress.status = BookProgressStatus.COMPLETED
    progress.completed_at = _utcnow()
    create_hidden_children(progress)
    reveal_saved_children(progress)

def finish_student_book(progress):
    if progress.student_id is None:
        raise ValueError("This progress row does not belong to a student.")

    if progress.status == BookProgressStatus.AWAITING_TEST:
        return

    if progress.status != BookProgressStatus.IN_PROGRESS:
        raise ValueError("Only an in-progress student book can be finished.")

    progress.status = BookProgressStatus.AWAITING_TEST

def finalize_student_test_set(set_attempt, assignment, progress):
    if set_attempt.classroom_assignment_id != assignment.id:
        raise ValueError("Attempt and assignment do not match.")
    if set_attempt.student_id != progress.student_id:
        raise ValueError("Attempt and book progress belong to different students.")
    if assignment.book.id != progress.book_id:
        raise ValueError("The test set is for a different book.")

    if set_attempt.passed is None:
        passed = evaluate_test_set_attempt(set_attempt, assignment)
    else:
        passed = set_attempt.passed

    if passed is None:
        return None

    if passed:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        progress.status = BookProgressStatus.COMPLETED
        progress.completed_at = now
        create_hidden_children(progress)
        reveal_saved_children(progress)
    else:
        progress.status = BookProgressStatus.RETAKE_REQUIRED

    return passed