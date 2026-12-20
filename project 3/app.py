import os
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, flash, g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.sqlite")

app = Flask(__name__)
app.secret_key = "change-this-secret-key"  # needed for flash messages

PER_PAGE = 5
DEPARTMENTS = ("HR", "IT", "Finance", "Sales", "Marketing", "Operations")

# Salary brackets for the dashboard: (label, lower bound inclusive, upper bound exclusive)
BRACKETS = [
    ("Below 40k", 0, 40000),
    ("40k - 50k", 40000, 50000),
    ("50k - 60k", 50000, 60000),
    ("60k - 70k", 60000, 70000),
    ("70k+", 70000, float("inf")),
]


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
        ("Manoj Kamat", "manoj@example.com", "9876500013", "Operations", 38000),
        ("Isha Bhat", "isha@example.com", "9876500014", "IT", 78000),
        ("Suresh Naik", "suresh@example.com", "9876500015", "Sales", 56000),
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


def safe_back():
    """Only allow redirects to a path on this site (prevents open redirects)."""
    back = request.form.get("back", "")
    if back.startswith("/") and not back.startswith("//") and "\\" not in back:
        return back
    return url_for("index")


# ---------------------------------------------------------------
# Employees page (CRUD + search + filter + pagination)
# ---------------------------------------------------------------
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
    back = safe_back()  # keep the user on the same filtered page after saving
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
    back = safe_back()
    db = get_db()
    db.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    db.commit()
    flash("Employee deleted.", "warning")
    return redirect(back)


# ---------------------------------------------------------------
# Dashboard page (analytics)
# ---------------------------------------------------------------
@app.route("/dashboard")
def dashboard():
    db = get_db()

    summary = db.execute(
        """
        SELECT COUNT(*)                  AS total,
               COALESCE(SUM(salary), 0)  AS payroll,
               COALESCE(AVG(salary), 0)  AS avg_salary,
               COALESCE(MAX(salary), 0)  AS max_salary
        FROM employees
        """
    ).fetchone()

    by_dept = db.execute(
        """
        SELECT department,
               COUNT(*)    AS count,
               SUM(salary) AS payroll,
               AVG(salary) AS avg_salary
        FROM employees
        GROUP BY department
        ORDER BY count DESC, department
        """
    ).fetchall()

    top = db.execute(
        "SELECT name, salary FROM employees ORDER BY salary DESC, name LIMIT 5"
    ).fetchall()

    # Salary distribution: bucket every salary into a bracket
    salaries = [r["salary"] for r in db.execute("SELECT salary FROM employees")]
    bracket_counts = [
        sum(1 for s in salaries if low <= s < high) for _, low, high in BRACKETS
    ]

    # Plain lists so they can be sent to Chart.js with |tojson
    charts = {
        "dept_labels": [r["department"] for r in by_dept],
        "dept_counts": [r["count"] for r in by_dept],
        "dept_avg": [round(r["avg_salary"]) for r in by_dept],
        "dept_payroll": [r["payroll"] for r in by_dept],
        "top_names": [r["name"] for r in top],
        "top_salaries": [r["salary"] for r in top],
        "range_labels": [label for label, _, _ in BRACKETS],
        "range_counts": bracket_counts,
    }

    return render_template(
        "dashboard.html", summary=summary, by_dept=by_dept, charts=charts
    )


if __name__ == "__main__":
    init_db()  # delete old db.sqlite (if any) and regenerate it
    app.run(debug=True, use_reloader=False)