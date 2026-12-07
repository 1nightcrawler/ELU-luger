from flask import abort, render_template, Response, jsonify, request
from . import main
from ..models import Book, BookContent

'''book view should go here'''
@main.route("/")
def index():
    return render_template('index.html')


@main.route("/book-map/demo")
def book_map_demo():
    display_name = request.args.get("name", "").strip()[:60]
    if not display_name:
        abort(400)
    books = [
        {"title": book.title, "author": book.author}
        for book in Book.query.filter(
            Book.is_available.is_(True)
        ).order_by(Book.title).limit(7).all()
    ]
    sample_books = [
        {"title": "Kevade", "author": "Oskar Luts"},
        {"title": "The Paper Kingdom", "author": "Demo author"},
        {"title": "The Clockwork Forest", "author": "Demo author"},
        {"title": "The Secret Lighthouse", "author": "Demo author"},
        {"title": "The Moonlit Library", "author": "Demo author"},
        {"title": "The River of Stars", "author": "Demo author"},
        {"title": "The Hidden Garden", "author": "Demo author"},
    ]
    books.extend(sample_books[len(books):])
    return render_template(
        "book_map_demo.html",
        display_name=display_name,
        books=books,
    )


@main.route("/book/info/<int:book_id>")
def book_info(book_id):
    return render_template('book_info.html', book_id=book_id)

@main.route("/book/content/<int:book_id>")
def book_content(book_id):
    return render_template('book_content.html', book_id=book_id)

@main.route("/statistics")
def statistics():
    return render_template('statistics.html')

@main.route("/settings")
def settings():
    return render_template('settings.html')

@main.route("/leaderboard")
def leaderboard():
    return render_template('leaderboard.html')
