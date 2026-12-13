from flask import redirect, render_template, url_for
from . import main
from ..models import Book

'''book view should go here'''
@main.route("/")
def index():
    return redirect(url_for("main.book_map"))


@main.route("/book-map")
def book_map():
    books = [
        {
            "id": book.id,
            "title": book.title,
            "author": book.author,
            "pages": book.pages,
        }
        for book in Book.query.filter(
            Book.is_available.is_(True)
        ).order_by(Book.title).all()
    ]
    return render_template("book_map.html", books=books)


@main.route("/book/info/<int:book_id>")
def book_info(book_id):
    book = Book.query.filter_by(id=book_id).first_or_404()
    return render_template(
        "book_info.html",
        book_id=book.id,
        book_title=book.title,
        book_author=book.author,
    )


@main.route("/book/content/<int:book_id>")
def book_content(book_id):
    book = Book.query.filter_by(id=book_id).first_or_404()
    return render_template(
        "book_content.html",
        book_id=book.id,
        book_title=book.title,
        book_author=book.author,
    )

@main.route("/statistics")
def statistics():
    return render_template('statistics.html')

@main.route("/settings")
def settings():
    return render_template('settings.html')

@main.route("/leaderboard")
def leaderboard():
    return render_template('leaderboard.html')
