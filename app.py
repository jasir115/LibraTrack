import os
import re
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import database

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("Set the SECRET_KEY environment variable before starting LibraTrack.")
database.init_db()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)
    return session["csrf"]


@app.before_request
def protect_forms():
    if request.method == "POST":
        if not request.form.get("csrf_token") or request.form.get("csrf_token") != session.get("csrf"):
            abort(400)


@app.context_processor
def template_globals():
    return {"csrf_token": csrf_token, "today": date.today().isoformat()}


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped


@app.route("/setup", methods=["GET", "POST"])
def setup():
    with database.connect() as db:
        # Lock the database before checking so two first-time setup requests
        # cannot both create an administrator.
        if request.method == "POST":
            db.execute("BEGIN IMMEDIATE")
        exists = db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        if exists:
            return redirect(url_for("login"))
        if request.method == "POST":
            username, password = request.form.get("username", "").strip(), request.form.get("password", "")
            if len(username) < 3 or len(password) < 8:
                flash("Username must have 3 characters and password at least 8.", "danger")
            else:
                db.execute("INSERT INTO users(username,password_hash) VALUES (?,?)", (username, generate_password_hash(password)))
                flash("Administrator created. Please sign in.", "success")
                return redirect(url_for("login"))
    return render_template("setup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    with database.connect() as db:
        if not db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return redirect(url_for("setup"))
    if request.method == "POST":
        with database.connect() as db:
            user = db.execute("SELECT * FROM users WHERE username=?", (request.form.get("username", "").strip(),)).fetchone()
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"], session["username"] = user["id"], user["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/dashboard")
@login_required
def dashboard():
    with database.connect() as db:
        stats = {
            "books": db.execute("SELECT COALESCE(SUM(total_copies),0) n FROM books").fetchone()["n"],
            "available": db.execute("SELECT COALESCE(SUM(total_copies - (SELECT COUNT(*) FROM loans l WHERE l.book_id=b.id AND l.return_date IS NULL)),0) n FROM books b").fetchone()["n"],
            "members": db.execute("SELECT COUNT(*) n FROM members").fetchone()["n"],
            "issued": db.execute("SELECT COUNT(*) n FROM loans WHERE return_date IS NULL").fetchone()["n"],
            "overdue": db.execute("SELECT COUNT(*) n FROM loans WHERE return_date IS NULL AND due_date < ?", (date.today().isoformat(),)).fetchone()["n"],
        }
        recent = db.execute("SELECT l.*,b.title,m.name FROM loans l JOIN books b ON b.id=l.book_id JOIN members m ON m.id=l.member_id ORDER BY l.id DESC LIMIT 8").fetchall()
    return render_template("dashboard.html", stats=stats, recent=recent)


@app.route("/books", methods=["GET", "POST"])
@login_required
def books():
    with database.connect() as db:
        if request.method == "POST":
            action = request.form.get("action")
            if action == "category":
                name = request.form.get("name", "").strip()
                try:
                    if not name: raise ValueError()
                    db.execute("INSERT INTO categories(name) VALUES (?)", (name,))
                    flash("Category added.", "success")
                except (sqlite3.IntegrityError, ValueError): flash("Enter a unique category name.", "danger")
            else:
                values = (request.form.get("title", "").strip(), request.form.get("author", "").strip(), request.form.get("isbn", "").strip() or None, request.form.get("category_id") or None, request.form.get("description", "").strip(), request.form.get("total_copies", "0"))
                try:
                    if not values[0] or not values[1] or int(values[5]) < 0: raise ValueError()
                    if action == "edit":
                        bid = int(request.form["id"])
                        active = db.execute("SELECT COUNT(*) n FROM loans WHERE book_id=? AND return_date IS NULL", (bid,)).fetchone()["n"]
                        if int(values[5]) < active: raise ValueError()
                        db.execute("UPDATE books SET title=?,author=?,isbn=?,category_id=?,description=?,total_copies=? WHERE id=?", (*values, bid))
                    else: db.execute("INSERT INTO books(title,author,isbn,category_id,description,total_copies) VALUES (?,?,?,?,?,?)", values)
                    flash("Book saved.", "success")
                except (sqlite3.IntegrityError, ValueError): flash("Check the fields. ISBN must be unique and copies cannot be below active loans.", "danger")
            return redirect(url_for("books"))
        q = request.args.get("q", "").strip()
        rows = db.execute("SELECT b.*,c.name category, b.total_copies-(SELECT COUNT(*) FROM loans l WHERE l.book_id=b.id AND l.return_date IS NULL) available FROM books b LEFT JOIN categories c ON c.id=b.category_id WHERE b.title LIKE ? OR b.author LIKE ? OR COALESCE(b.isbn,'') LIKE ? ORDER BY b.title", (f"%{q}%",)*3).fetchall()
        cats = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    return render_template("books.html", books=rows, categories=cats, q=q)


@app.post("/books/<int:bid>/delete")
@login_required
def delete_book(bid):
    with database.connect() as db:
        try:
            cursor = db.execute("DELETE FROM books WHERE id=? AND NOT EXISTS (SELECT 1 FROM loans WHERE book_id=?)", (bid, bid))
            if cursor.rowcount:
                flash("Book deleted.", "success")
            else:
                flash("A book with loan history cannot be deleted.", "danger")
        except sqlite3.IntegrityError: flash("Cannot delete this book.", "danger")
    return redirect(url_for("books"))


@app.post("/categories/<int:cid>")
@login_required
def manage_category(cid):
    action = request.form.get("action")
    with database.connect() as db:
        try:
            if action == "delete":
                db.execute("DELETE FROM categories WHERE id=?", (cid,))
                flash("Category deleted. Books in it are now uncategorized.", "success")
            else:
                name = request.form.get("name", "").strip()
                if not name:
                    raise ValueError()
                db.execute("UPDATE categories SET name=? WHERE id=?", (name, cid))
                flash("Category updated.", "success")
        except (sqlite3.IntegrityError, ValueError):
            flash("Enter a unique, non-empty category name.", "danger")
    return redirect(url_for("books"))


@app.route("/members", methods=["GET", "POST"])
@login_required
def members():
    with database.connect() as db:
        if request.method == "POST":
            action = request.form.get("action", "save")
            if action == "status":
                try:
                    member_id = int(request.form.get("id", ""))
                    cursor = db.execute("UPDATE members SET active=1-active WHERE id=?", (member_id,))
                    if cursor.rowcount:
                        flash("Membership status updated.", "success")
                    else:
                        flash("Member not found.", "danger")
                except ValueError:
                    flash("Choose a valid member.", "danger")
            else:
                vals = (request.form.get("name", "").strip(), request.form.get("email", "").strip(), request.form.get("phone", "").strip(), request.form.get("address", "").strip())
                try:
                    name, email, phone, address = vals
                    valid_email = re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
                    if not name or len(name) > 100 or not valid_email or len(email) > 254:
                        raise ValueError()
                    if len(phone) > 40 or len(address) > 500:
                        raise ValueError()
                    if request.form.get("id"):
                        member_id = int(request.form["id"])
                        cursor = db.execute("UPDATE members SET name=?,email=?,phone=?,address=? WHERE id=?", (*vals, member_id))
                        if not cursor.rowcount:
                            flash("Member not found.", "danger")
                            return redirect(url_for("members"))
                    else:
                        db.execute("INSERT INTO members(name,email,phone,address,membership_date) VALUES (?,?,?,?,?)", (*vals, date.today().isoformat()))
                    flash("Member saved.", "success")
                except (sqlite3.IntegrityError, ValueError):
                    flash("Enter a name and valid unique email. Phone and address must fit their fields.", "danger")
            return redirect(url_for("members"))
        q = request.args.get("q", "").strip()
        rows = db.execute("SELECT * FROM members WHERE name LIKE ? OR email LIKE ? OR phone LIKE ? ORDER BY name", (f"%{q}%",)*3).fetchall()
    return render_template("members.html", members=rows, q=q)


@app.post("/members/<int:member_id>/delete")
@login_required
def delete_member(member_id):
    with database.connect() as db:
        cursor = db.execute(
            "DELETE FROM members WHERE id=? AND NOT EXISTS (SELECT 1 FROM loans WHERE member_id=?)",
            (member_id, member_id),
        )
        if cursor.rowcount:
            flash("Member deleted.", "success")
        else:
            flash("A member with borrowing history cannot be deleted.", "danger")
    return redirect(url_for("members"))


@app.route("/loans", methods=["GET", "POST"])
@login_required
def loans():
    if request.method == "POST":
        try:
            book_id = int(request.form["book_id"])
            member_id = int(request.form["member_id"])
        except (KeyError, ValueError):
            flash("Choose a valid book and member.", "danger")
            return redirect(url_for("loans"))

        try:
            with database.connect() as db:
                # Hold the write lock while checking availability and creating the loan.
                db.execute("BEGIN IMMEDIATE")
                member = db.execute(
                    "SELECT active FROM members WHERE id=?", (member_id,)
                ).fetchone()
                if not member or not member["active"]:
                    raise ValueError("Inactive or missing member.")
                if database.available(db, book_id) < 1:
                    raise ValueError("No copies are available.")
                active_loan = db.execute(
                    "SELECT 1 FROM loans WHERE book_id=? AND member_id=? AND return_date IS NULL",
                    (book_id, member_id),
                ).fetchone()
                if active_loan:
                    raise ValueError("This member already has this book.")

                issue_date = date.today()
                due_date = issue_date + timedelta(days=14)
                db.execute(
                    "INSERT INTO loans(book_id,member_id,issue_date,due_date) VALUES (?,?,?,?)",
                    (book_id, member_id, issue_date.isoformat(), due_date.isoformat()),
                )
            flash("Book issued for 14 days.", "success")
        except ValueError as error:
            flash(str(error), "danger")
        return redirect(url_for("loans"))

    with database.connect() as db:
        issued = db.execute("SELECT l.*,b.title,m.name,CASE WHEN l.due_date < ? THEN 'overdue' ELSE 'issued' END display_status FROM loans l JOIN books b ON b.id=l.book_id JOIN members m ON m.id=l.member_id WHERE l.return_date IS NULL ORDER BY l.due_date", (date.today().isoformat(),)).fetchall()
        book_rows = db.execute("SELECT b.id,b.title,b.total_copies-(SELECT COUNT(*) FROM loans l WHERE l.book_id=b.id AND l.return_date IS NULL) available FROM books b").fetchall()
        member_rows = db.execute("SELECT * FROM members WHERE active=1 ORDER BY name").fetchall()
    return render_template("loans.html", loans=issued, books=book_rows, members=member_rows)


@app.post("/loans/<int:lid>/return")
@login_required
def return_book(lid):
    with database.connect() as db:
        # Lock the database before reading the loan so simultaneous return
        # requests cannot process the same loan twice.
        db.execute("BEGIN IMMEDIATE")
        loan = db.execute("SELECT * FROM loans WHERE id=? AND return_date IS NULL", (lid,)).fetchone()
        if not loan:
            flash("This loan was already returned or could not be found.", "warning")
        else:
            today = date.today()
            overdue = max(0, (today - date.fromisoformat(loan["due_date"])).days)
            fine = overdue * 5
            db.execute(
                "UPDATE loans SET return_date=?,fine_amount=?,status='returned' WHERE id=?",
                (today.isoformat(), fine, lid),
            )
            flash(
                f"Book returned. Overdue days: {overdue}. Fine: ₹{fine}.",
                "success",
            )
    return redirect(url_for("loans"))


@app.route("/reports")
@login_required
def reports():
    mode = request.args.get("type", "inventory")
    q = request.args.get("q", "").strip()
    with database.connect() as db:
        if mode == "history":
            member_id = request.args.get("member_id", "")
            rows = db.execute(
                """SELECT l.*,b.title,m.name
                   FROM loans l
                   JOIN books b ON b.id=l.book_id
                   JOIN members m ON m.id=l.member_id
                   WHERE (?='' OR CAST(m.id AS TEXT)=?)
                     AND (m.name LIKE ? OR b.title LIKE ?)
                   ORDER BY l.id DESC""",
                (member_id, member_id, f"%{q}%", f"%{q}%"),
            ).fetchall()
        elif mode in ("issued", "overdue"):
            condition = "l.return_date IS NULL" if mode == "issued" else "l.return_date IS NULL AND l.due_date < ?"
            params = (f"%{q}%", f"%{q}%")
            if mode == "overdue":
                params = (date.today().isoformat(), *params)
            rows = db.execute(
                f"""SELECT l.*,b.title,m.name
                    FROM loans l
                    JOIN books b ON b.id=l.book_id
                    JOIN members m ON m.id=l.member_id
                    WHERE {condition} AND (b.title LIKE ? OR m.name LIKE ?)
                    ORDER BY l.due_date""",
                params,
            ).fetchall()
        elif mode in ("inventory", "available"):
            book_query = """SELECT b.*,c.name category,
                              b.total_copies-(SELECT COUNT(*) FROM loans l
                                               WHERE l.book_id=b.id AND l.return_date IS NULL) available
                              FROM books b LEFT JOIN categories c ON c.id=b.category_id
                              WHERE b.title LIKE ? OR b.author LIKE ? OR COALESCE(b.isbn,'') LIKE ?"""
            params = (f"%{q}%",) * 3
            if mode == "available":
                rows = db.execute(
                    f"SELECT * FROM ({book_query}) WHERE available > 0 ORDER BY title",
                    params,
                ).fetchall()
            else:
                rows = db.execute(f"{book_query} ORDER BY b.title", params).fetchall()
        else:
            mode = "inventory"
            rows = db.execute(
                """SELECT b.*,c.name category,
                   b.total_copies-(SELECT COUNT(*) FROM loans l
                                   WHERE l.book_id=b.id AND l.return_date IS NULL) available
                   FROM books b LEFT JOIN categories c ON c.id=b.category_id
                   WHERE b.title LIKE ? OR b.author LIKE ? OR COALESCE(b.isbn,'') LIKE ?
                   ORDER BY b.title""",
                (f"%{q}%",) * 3,
            ).fetchall()
        member_rows = db.execute("SELECT id,name FROM members ORDER BY name").fetchall()
    return render_template("reports.html", rows=rows, mode=mode, members=member_rows, selected=request.args.get("member_id", ""), q=q)


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1")
