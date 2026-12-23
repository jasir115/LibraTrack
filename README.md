# LibraTrack

LibraTrack is a personal library management project built with Flask and SQLite. It provides a small admin workspace for managing a catalogue, registering members, recording loans and returns, and reviewing reports.

## Features

- One-time setup for the first administrator, hashed passwords, session login/logout, and CSRF protection for forms.
- Book and category management, ISBN uniqueness, catalogue search, and availability calculated from active loans.
- Member registration, editing, search, activation controls, borrowing history, and deletion only when no loan history exists.
- Book issuing to active members, with a 14-day due date and transaction-protected copy checks.
- Book returns with saved return dates and fines of ₹5 per overdue day.
- Dashboard statistics and available-book, inventory, issued-loan, overdue-loan, and member-history reports.
- Responsive Bootstrap 5 layout with custom CSS.

## Technology

- Python 3.10 or later
- Flask and Jinja2
- SQLite through Python's built-in `sqlite3` module
- Werkzeug password hashing
- Bootstrap 5, HTML, CSS, and small amounts of JavaScript
- Gunicorn for Linux hosting

## Project structure

```text
app.py                 Flask routes and application logic
database.py            SQLite schema, connection helper, availability calculation
docs/                  Entity relationship diagram and SQL schema reference
templates/             Jinja2 pages
static/css/style.css   Responsive custom styles
static/js/app.js        Space for shared browser behavior
requirements.txt       Flask and Gunicorn dependencies
.gitignore              Local files and secrets excluded from Git
.env.example            Names and examples of environment variables
README.md               Setup, usage, and deployment notes
TEST_CASES.md           Manual checklist for requirement verification
```

## Set up locally

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SECRET_KEY = [guid]::NewGuid().ToString() + [guid]::NewGuid().ToString()
python app.py
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python app.py
```

Open `http://127.0.0.1:5000/`, choose **Continue to librarian sign in**, and create the first administrator when the app directs you to setup. The setup page becomes unavailable for account creation after an administrator exists. There are no default credentials.

The app requires `SECRET_KEY`; it stops with an error if the variable is missing. `.env.example` is a reference file and is not loaded automatically. Set environment variables in your terminal or hosting dashboard.

## Database

The app initializes `library.db` beside `app.py` when it starts. Set `LIBRATRACK_DB` to use a different path. The database contains these tables:

The [ER diagram](docs/er-diagram.svg) shows the table relationships and columns. The matching [SQLite schema file](docs/database-schema.sql) documents the DDL used by the application.

![LibraTrack entity relationship diagram](docs/er-diagram.svg)

The [database schema diagram](docs/schema-diagram.svg) presents each table's SQL type and constraints in a separate column-level view.

- `users`: administrator usernames and password hashes.
- `categories`: unique catalogue categories.
- `books`: title, author, optional unique ISBN, category, description, and total copies.
- `members`: contact information, membership date, and active status.
- `loans`: book/member links, issue and due dates, return date, fine, and status.

SQLite foreign-key enforcement is enabled on each database connection. Loan records remain after a return. Books and members with loan history cannot be deleted.

## Library rules

- A new loan is due 14 days after its issue date.
- Available copies equal total copies minus active loans.
- A loan cannot be created for an inactive member or a book with no available copies.
- The same member cannot have duplicate active loans for the same book.
- The fine is `max(0, days after due date) × ₹5`.
- Returning a book saves its return date and fine and makes the copy available again.

## How the app is organized

- `/setup` creates the initial administrator. `/login` verifies the password hash and starts the session. `/dashboard`, `/books`, `/members`, `/loans`, and `/reports` require login.
- `/dashboard` reads summary counts from SQLite and renders the cards and recent loan activity.
- `/books` handles catalogue search, book changes, and category creation. Category rename and delete have their own POST route.
- `/members` handles registration, edits, search, and status changes. A member's History link opens a filtered report.
- `/loans` checks stock and active membership inside a write transaction before recording a loan. The return route saves return information and calculates the fine.
- `/reports` displays available books, full inventory, current loans, overdue loans, or member borrowing history.

Form changes use POST requests and include CSRF tokens. SQL statements use parameter placeholders for submitted values.

## Deploying on Render (optional)

Create a Python web service connected to the LibraTrack GitHub repository.

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn --bind 0.0.0.0:$PORT app:app`
- Environment variable: set a strong `SECRET_KEY`.
- For SQLite, set `LIBRATRACK_DB` to a path on persistent storage.

Render's ordinary service filesystem can be ephemeral, so a local SQLite database file may not survive redeploys or restarts. Use a persistent disk where available or move to a hosted database such as PostgreSQL for durable production data. This project currently uses SQLite only.

## GitHub repository

Source code: [github.com/jasir115/LibraTrack](https://github.com/jasir115/LibraTrack)

Clone the project with:

```bash
git clone https://github.com/jasir115/LibraTrack.git
cd LibraTrack
```

To publish changes from your existing local clone, review what will be staged, commit, and push to the configured `origin` remote:

```bash
git status --short
git add -A
git diff --cached --check
git diff --cached --name-only
git commit -m "Describe your change"
git push origin main
```

`.gitignore` excludes local databases, virtual environments, `.env` files, and Python cache files. Check the staged file list before committing; never stage a real secret key or private data. If public access is required, open the repository in a signed-out browser to confirm its visibility.

## Potential next steps

- Add a repeatable automated test suite.
- Add pagination for larger catalogues.
- Add PostgreSQL support for hosted deployments.
- Add fine payment tracking and downloadable reports.
