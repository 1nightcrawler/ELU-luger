from collections import Counter
from random import randint, choice, choices, random
from flask import current_app
from sqlalchemy import select

from .. import db
from ..models import Book, BookProgress, BookProgressStatus, BookTestSet, ClassroomBookAssignment

# How many children/branches can diverge from a book
# Can change params in config.py
def choose_child_count(eligible_count: int, *, is_root: bool) -> int:
    if eligible_count <= 0:
        return 0

    if is_root:
        minimum = current_app.config["BOOK_MAP_ROOT_CHILDREN_MIN"]
        maximum = current_app.config["BOOK_MAP_ROOT_CHILDREN_MAX"]
    else:
        minimum = current_app.config["BOOK_MAP_FOLLOWUP_CHILDREN_MIN"]
        maximum = current_app.config["BOOK_MAP_FOLLOWUP_CHILDREN_MAX"]

    low = min(minimum, eligible_count)
    high = min(maximum, eligible_count)
    return randint(low, high)

##Used to get teacher selected books
def _eligible_books(parent_progress):
    if (parent_progress.user_id is None) == (parent_progress.student_id is None):
        raise ValueError("Progress must belong to exactly one learner.")

    learner_filter = (
        BookProgress.user_id == parent_progress.user_id
        if parent_progress.user_id is not None
        else BookProgress.student_id == parent_progress.student_id
    )

    used_ids = select(BookProgress.book_id).where(learner_filter)

    query = Book.query.filter(
        Book.is_available.is_(True),
        ~Book.id.in_(used_ids)
    )

    if parent_progress.student_id is not None:
        assigned_ids = (
            select(BookTestSet.book_id)
            .join(
                ClassroomBookAssignment,
                ClassroomBookAssignment.test_set_id == BookTestSet.id,
            )
            .where(
                ClassroomBookAssignment.classroom_id == parent_progress.student.classroom_id,
                ClassroomBookAssignment.is_active.is_(True),
                BookTestSet.is_published.is_(True),
                BookTestSet.tests.any(),
            )
            .distinct()
        )
        query = query.filter(Book.id.in_(assigned_ids))

    return query.all()

##Used to pick books for users
def _pick_diverse_books(candidates, count, category_weights, exploration_rate):
    remaining = list(candidates)
    selected = []
    category_counts = Counter()

    for _ in range(min(count, len(remaining))):
        category_ids = {
            category.id
            for book in remaining
            for category in book.categories
        }

        if random() < exploration_rate or not category_ids:
            book = choice(remaining)
        else:
            ids = list(category_ids)
            weights = [
                max(category_weights.get(category_id, 0.0), 0.1)
                / (1 + category_counts[category_id])
                for category_id in ids
            ]
            target_id = choices(ids, weights=weights, k=1)[0]
            category_pool = [
                book for book in remaining
                if any(category.id == target_id for category in book.categories)
            ]
            book = choice(category_pool)

        selected.append(book)
        remaining.remove(book)

        for category in book.categories:
            category_counts[category.id] += 1

    return selected

def create_hidden_children(parent_progress):
    if parent_progress.status != BookProgressStatus.COMPLETED:
        raise ValueError("Children can only be generated for a completed book.")

    # Return saved rows rather than reshuffling on a later request.
    if parent_progress.children:
        return list(parent_progress.children)

    candidates = _eligible_books(parent_progress)
    count = choose_child_count(
        len(candidates),
        is_root=parent_progress.parent_progress_id is None,
    )
    if count == 0:
        return []

    if parent_progress.user_id is not None:
        category_weights = {
            preference.category_id: preference.weight
            for preference in parent_progress.user.category_preferences
        }
        exploration_rate = current_app.config[
            "USER_RECOMMENDATION_EXPLORATION_RATE"
        ]
    else:
        category_weights = {}
        exploration_rate = 0.0

    selected = _pick_diverse_books(
        candidates, count, category_weights, exploration_rate
    )

    children = []
    for book in selected:
        score = sum(
            category_weights.get(category.id, 0.0)
            for category in book.categories
        )
        reason = (
            "Assigned by your classroom"
            if parent_progress.student_id is not None
            else ("Matches your preferred categories" if score else "Explore a category")
        )

        child = BookProgress(
            book_id=book.id,
            user_id=parent_progress.user_id,
            student_id=parent_progress.student_id,
            parent=parent_progress,
            status=BookProgressStatus.HIDDEN,
            recommendation_score=score,
            recommendation_reason=reason,
        )
        db.session.add(child)
        children.append(child)

    return children

##User starter book recommendations
def _eligible_user_books(user):
    used_ids = select(BookProgress.book_id).where(BookProgress.user_id == user.id)

    return Book.query.filter(
        Book.is_available.is_(True),
        ~Book.id.in_(used_ids)
    ).all()

def _eligible_student_books(student):
    if student.id is None or student.classroom_id is None:
        raise ValueError("A persisted student with a classroom is required.")

    used_ids = select(BookProgress.book_id).where(
        BookProgress.student_id == student.id
    )
    assigned_ids = (
        select(BookTestSet.book_id)
        .join(
            ClassroomBookAssignment,
            ClassroomBookAssignment.test_set_id == BookTestSet.id,
        )
        .where(
            ClassroomBookAssignment.classroom_id == student.classroom_id,
            ClassroomBookAssignment.is_active.is_(True),
            BookTestSet.is_published.is_(True),
            BookTestSet.tests.any(),
        )
        .distinct()
    )

    return Book.query.filter(
        Book.is_available.is_(True),
        Book.id.in_(assigned_ids),
        ~Book.id.in_(used_ids),
    ).all()


def create_student_starter_choices(student):
    if student.id is None or student.classroom_id is None:
        raise ValueError("A persisted student with a classroom is required.")

    existing = BookProgress.query.filter_by(
        student_id=student.id,
        parent_progress_id=None,
        status=BookProgressStatus.STARTER_CHOICE,
    ).all()
    if existing:
        return existing

    if BookProgress.query.filter_by(student_id=student.id).first():
        raise ValueError("This student already has book progress.")

    candidates = _eligible_student_books(student)
    count = min(current_app.config["BOOK_MAP_STARTER_CHOICES"], len(candidates))
    if count == 0:
        return []

    selected = _pick_diverse_books(
        candidates,
        count,
        category_weights={},
        exploration_rate=0.0,
    )
    choices_for_student = [
        BookProgress(
            student_id=student.id,
            book_id=book.id,
            status=BookProgressStatus.STARTER_CHOICE,
            recommendation_score=0.0,
            recommendation_reason="Assigned by your classroom",
        )
        for book in selected
    ]
    db.session.add_all(choices_for_student)
    return choices_for_student


def select_student_starter(student, selected_progress):
    if student.id is None:
        raise ValueError("A persisted student is required.")
    if (
        selected_progress.student_id != student.id
        or selected_progress.parent_progress_id is not None
    ):
        raise ValueError("That row is not one of this student's root choices.")

    # Repeating a successful selection is harmless.
    if selected_progress.status == BookProgressStatus.AVAILABLE:
        return selected_progress

    if selected_progress.status != BookProgressStatus.STARTER_CHOICE:
        raise ValueError("This student starter choice is not selectable.")

    choices_for_student = BookProgress.query.filter_by(
        student_id=student.id,
        parent_progress_id=None,
        status=BookProgressStatus.STARTER_CHOICE,
    ).all()
    if not any(choice.id == selected_progress.id for choice in choices_for_student):
        raise ValueError("That row is not one of this student's current choices.")

    for choice in choices_for_student:
        choice.status = (
            BookProgressStatus.AVAILABLE
            if choice.id == selected_progress.id
            else BookProgressStatus.DISMISSED
        )

    return selected_progress


def create_starter_choices(user):
    existing = BookProgress.query.filter_by(
        user_id = user.id,
        parent_progress_id = None,
        status = BookProgressStatus.STARTER_CHOICE
    ).all()
    if existing:
        return existing

    if BookProgress.query.filter_by(user_id=user.id).first():
        raise ValueError("This user already has book progress")

    candidates = _eligible_user_books(user)
    count = min(current_app.config["BOOK_MAP_STARTER_CHOICES"], len(candidates))
    if count == 0:
        return []

    weights = {
        preference.category_id: preference.weight
        for preference in user.category_preferences
    }

    selected = _pick_diverse_books(candidates, count, weights, current_app.config["USER_RECOMMENDATION_EXPLORATION_RATE"])

    rows = []
    for book in selected:
        score = sum(weights.get(category.id, 0.0) for category in book.categories)
        rows.append(BookProgress(
            user_id=user.id,
            book_id=book.id,
            status=BookProgressStatus.STARTER_CHOICE,
            recommendation_score=score,
            recommendation_reason=(
                "Matches your preferred categories"
                if score else "Explore a category"
            ),
        ))

    db.session.add_all(rows)
    return rows
