from flask import redirect, render_template, send_file, url_for
from . import main
from ..demo_books import LIBAHUNT_DEMO_BOOK, get_libahunt_cover_path
from ..models import Book

'''book view should go here'''
@main.route("/")
def index():
    return redirect(url_for("main.book_map"))


@main.route("/book-map")
def book_map():
    books = [
        {
            **LIBAHUNT_DEMO_BOOK,
            "href": url_for("main.demo_libahunt_info"),
            "cover_url": url_for("main.demo_libahunt_cover"),
        }
    ]
    return render_template("book_map.html", books=books)


@main.route("/book/info/demo/libahunt")
def demo_libahunt_info():
    return render_template(
        "book_info.html",
        book_id="demo-libahunt",
        book_title=LIBAHUNT_DEMO_BOOK["title"],
        book_author=LIBAHUNT_DEMO_BOOK["author"],
        cover_url=url_for("main.demo_libahunt_cover"),
        info_fetch_url=url_for("api.get_demo_libahunt"),
        read_url=url_for("main.demo_libahunt_content"),
    )


@main.route("/demo/libahunt/cover")
def demo_libahunt_cover():
    return send_file(get_libahunt_cover_path(), mimetype="image/jpeg")


@main.route("/book/info/<int:book_id>")
def book_info(book_id):
    book = Book.query.filter_by(id=book_id).first_or_404()
    return render_template(
        "book_info.html",
        book_id=book.id,
        book_title=book.title,
        book_author=book.author,
        cover_url=url_for("static", filename="assets/placeholder_book_cover.jpg"),
        info_fetch_url=url_for("api.get_book", id=book.id),
        read_url=url_for("main.book_content", book_id=book.id),
    )


@main.route("/book/content/demo/libahunt")
def demo_libahunt_content():
    return render_template(
        "book_content.html",
        book_id="demo-libahunt",
        book_title=LIBAHUNT_DEMO_BOOK["title"],
        book_author=LIBAHUNT_DEMO_BOOK["author"],
        content_url=url_for("api.get_demo_libahunt_content"),
        book_info_url=url_for("main.demo_libahunt_info"),
    )


@main.route("/book/content/<int:book_id>")
def book_content(book_id):
    book = Book.query.filter_by(id=book_id).first_or_404()
    return render_template(
        "book_content.html",
        book_id=book.id,
        book_title=book.title,
        book_author=book.author,
        content_url=url_for("api.get_book_content", book_id=book.id),
        book_info_url=url_for("main.book_info", book_id=book.id),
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
