import os
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, flash, g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.sqlite")

app = Flask(__name__)
app.secret_key = "change-this-secret-key"  # needed for flash messages

PER_PAGE = 5
DEPARTMENTS = ("HR", "IT", "Finance", "Sales", "Marketing", "Operations")


def get_db():
    """Open one connection per request and reuse it."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Delete db.sqlite if it exists, then create it again with sample data."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE employees (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            email      TEXT    NOT NULL UNIQUE,
            phone      TEXT    NOT NULL,
            department TEXT    NOT NULL,
            salary     INTEGER NOT NULL
        )
        """
    )
    sample = [
        ("Aarav Sharma", "aarav@example.com", "9876500001", "IT", 65000),
        ("Priya Patil", "priya@example.com", "9876500002", "HR", 48000),
        ("Rohan Desai", "rohan@example.com", "9876500003", "Finance", 55000),
        ("Sneha Kulkarni", "sneha@example.com", "9876500004", "Sales", 42000),
        ("Vikram Joshi", "vikram@example.com", "9876500005", "IT", 72000),
        ("Ananya Rao", "ananya@example.com", "9876500006", "Marketing", 50000),
        ("Karan Mehta", "karan@example.com", "9876500007", "Operations", 45000),
        ("Divya Nair", "divya@example.com", "9876500008", "IT", 68000),
        ("Rahul Verma", "rahul@example.com", "9876500009", "Sales", 40000),
        ("Neha Gupta", "neha@example.com", "9876500010", "HR", 52000),
        ("Aditya Singh", "aditya@example.com", "9876500011", "Finance", 61000),
        ("Pooja Hegde", "pooja@example.com", "9876500012", "Marketing", 47000),
    ]
    conn.executemany(
        "INSERT INTO employees (name, email, phone, department, salary) VALUES (?, ?, ?, ?, ?)",
        sample,
    )
    conn.commit()
    conn.close()


def validate(form):
    """Return (clean_data, error_message). error_message is None when valid."""
    name = form.get("name", "").strip()
    email = form.get("email", "").strip().lower()
    phone = form.get("phone", "").strip()
    department = form.get("department", "").strip()
    salary = form.get("salary", "").strip()

    if not (name and email and phone and department and salary):
        return None, "All fields are required."
    if "@" not in email or "." not in email.split("@")[-1]:
        return None, "Please enter a valid email address."
    if not phone.isdigit() or len(phone) != 10:
        return None, "Phone number must be 10 digits."
    if department not in DEPARTMENTS:
        return None, "Please select a valid department."
    if not salary.isdigit() or int(salary) <= 0:
        return None, "Salary must be a positive number."

    return (name[:50], email[:80], phone, department, int(salary)), None


@app.route("/")
def index():
    db = get_db()
    q = request.args.get("q", "").strip()
    dept = request.args.get("department", "").strip()
    page = request.args.get("page", 1, type=int)
    page = max(page, 1)

    # Build the WHERE clause for search + filter
    where, params = [], []
    if q:
        where.append("(name LIKE ? OR email LIKE ? OR phone LIKE ?)")
        params += [f"%{q}%"] * 3
    if dept in DEPARTMENTS:
        where.append("department = ?")
        params.append(dept)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    total = db.execute(f"SELECT COUNT(*) FROM employees {where_sql}", params).fetchone()[0]
    pages = max((total + PER_PAGE - 1) // PER_PAGE, 1)
    page = min(page, pages)

    employees = db.execute(
        f"SELECT * FROM employees {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [PER_PAGE, (page - 1) * PER_PAGE],
    ).fetchall()

    return render_template(
        "index.html",
        employees=employees,
        departments=DEPARTMENTS,
        q=q,
        dept=dept,
        page=page,
        pages=pages,
        total=total,
    )


@app.post("/add")
def add():
    data, error = validate(request.form)
    if error:
        flash(error, "danger")
        return redirect(url_for("index"))

    db = get_db()
    try:
        db.execute(
            "INSERT INTO employees (name, email, phone, department, salary) VALUES (?, ?, ?, ?, ?)",
            data,
        )
        db.commit()
        flash(f"Employee {data[0]} added.", "success")
    except sqlite3.IntegrityError:
        flash("An employee with this email already exists.", "danger")
    return redirect(url_for("index"))


@app.post("/update/<int:emp_id>")
def update(emp_id):
    data, error = validate(request.form)
    # keep the user on the same filtered page after saving
    back = request.form.get("back") or url_for("index")
    if error:
        flash(error, "danger")
        return redirect(back)

    db = get_db()
    try:
        db.execute(
            "UPDATE employees SET name = ?, email = ?, phone = ?, department = ?, salary = ? WHERE id = ?",
            data + (emp_id,),
        )
        db.commit()
        flash("Employee updated.", "info")
    except sqlite3.IntegrityError:
        flash("Another employee already uses this email.", "danger")
    return redirect(back)


@app.post("/delete/<int:emp_id>")
def delete(emp_id):
    back = request.form.get("back") or url_for("index")
    db = get_db()
    db.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    db.commit()
    flash("Employee deleted.", "warning")
    return redirect(back)


if __name__ == "__main__":
    init_db()  # delete old db.sqlite (if any) and regenerate it
    app.run(debug=True, use_reloader=False)