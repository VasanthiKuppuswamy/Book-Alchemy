import os
import requests
from flask import Flask, render_template, request, redirect, url_for, flash
from data_models import db, Author, Book


# Constants for books cover API
PLACEHOLDER_IMAGE = "https://via.placeholder.com/150x200?text=No+Cover"
COVER_API_URL = "https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg"


app = Flask(__name__)

basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{basedir}/data/library.sqlite'

db.init_app(app)


def get_cover_url(isbn):
    """Fetch a book's cover from open library in the jpg format, M size"""
    if not isbn:
        return PLACEHOLDER_IMAGE

    try:
        url = COVER_API_URL.format(isbn=isbn)
        response = requests.head(url)
        return url if response.status_code == 200 else PLACEHOLDER_IMAGE
    except requests.exceptions.RequestException as e:
        print(f"Error fetching cover for ISBN {isbn}: {e}")
        return PLACEHOLDER_IMAGE


@app.route('/')
def home():
    search_query = request.args.get('search', '').strip()
    sort_by = request.args.get('sort_by', default='title')  # Default sort by title

    try:
        # Always join with Author to ensure relationship exists
        query = db.session.query(Book).join(Author)

        if search_query:
            query = query.filter(
                db.or_(
                    Book.title.ilike(f'%{search_query}%'),
                    Author.name.ilike(f'%{search_query}%')
                )
            )

        # Explicitly specify the join condition for sorting
        if sort_by == 'author':
            query = query.order_by(Author.name)
        else:
            query = query.order_by(Book.title)

        books = query.all()

        for book in books:
            book.cover_url = get_cover_url(book.isbn)

    except Exception as e:
        flash('Error loading books. Please try again.', 'error')
        app.logger.error(f"Database error: {str(e)}")
        books = []

    return render_template('home.html',
                           books=books,
                           current_sort=sort_by,
                           search_query=search_query)


@app.route('/add_author', methods=['GET', 'POST'])
def add_author():
    if request.method == 'POST':
        new_author = Author(
            name=request.form['name'],
            birth_date=request.form.get('birth_date'),
            date_of_death=request.form.get('date_of_death')
        )
        db.session.add(new_author)
        db.session.commit()
        return redirect(url_for('add_author'))
    return render_template('add_author.html')


@app.route('/add_book', methods=['GET', 'POST'])
def add_book():
    if request.method == 'POST':
        new_book = Book(
            isbn=request.form['isbn'],
            title=request.form['title'],
            publication_year=request.form.get('publication_year'),
            author_id=request.form['author_id']
        )
        db.session.add(new_book)
        db.session.commit()
        return redirect(url_for('add_book'))
    authors = Author.query.all()
    return render_template('add_book.html', authors=authors)


@app.route('/book/<int:book_id>/delete', methods=['GET', 'POST'])
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)

    if request.method == 'GET':
        book.cover_url = get_cover_url(book.isbn)
        return render_template('delete_book.html', book=book)

    elif request.method == 'POST':
        try:
            author = book.author
            db.session.delete(book)

            # Delete author if they have no more books
            if author and not Book.query.filter_by(author_id=author.id).first():
                db.session.delete(author)

            db.session.commit()
            return redirect(url_for('home'))

        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Delete error: {str(e)}")
            return redirect(url_for('home'))


if __name__ == '__main__':
    app.run(port=5002)

