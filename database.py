import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = os.environ.get("LIBRATRACK_DB", str(Path(__file__).with_name("library.db")))


@contextmanager
def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
        CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, isbn TEXT UNIQUE, category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL, description TEXT NOT NULL DEFAULT '', total_copies INTEGER NOT NULL CHECK(total_copies >= 0));
        CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '', membership_date TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)));
        CREATE TABLE IF NOT EXISTS loans (id INTEGER PRIMARY KEY, book_id INTEGER NOT NULL REFERENCES books(id), member_id INTEGER NOT NULL REFERENCES members(id), issue_date TEXT NOT NULL, due_date TEXT NOT NULL, return_date TEXT, fine_amount REAL NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'issued' CHECK(status IN ('issued','returned')));
        CREATE INDEX IF NOT EXISTS idx_loans_active ON loans(book_id, status);
        """)


def available(db, book_id):
    row = db.execute("SELECT b.total_copies - (SELECT COUNT(*) FROM loans l WHERE l.book_id=b.id AND l.return_date IS NULL) AS n FROM books b WHERE b.id=?", (book_id,)).fetchone()
    return row["n"] if row else 0
