import os
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, flash, g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.sqlite")

app = Flask(__name__)
app.secret_key = "change-this-secret-key"  # needed for flash messages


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
    """Delete db.sqlite if it exists, then create it again."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE patients (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            name         TEXT    NOT NULL,
            age          INTEGER NOT NULL,
            gender       TEXT    NOT NULL,
            phone_number TEXT    NOT NULL,
            address      TEXT    NOT NULL,
            registered   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    patients = get_db().execute(
        "SELECT id, name, age, gender, phone_number, address, registered "
        "FROM patients ORDER BY id DESC"
    ).fetchall()
    return render_template("index.html", patients=patients)


@app.post("/register")
def register():
    name = request.form.get("name", "").strip()
    age = request.form.get("age", "").strip()
    gender = request.form.get("gender", "").strip()
    phone = request.form.get("phone_number", "").strip()
    address = request.form.get("address", "").strip()

    # Basic validation
    if not (name and age and gender and phone and address):
        flash("All fields are required.", "danger")
        return redirect(url_for("index"))
    if not age.isdigit() or not (0 <= int(age) <= 120):
        flash("Please enter a valid age (0-120).", "danger")
        return redirect(url_for("index"))
    if gender not in ("Male", "Female", "Other"):
        flash("Please select a valid gender.", "danger")
        return redirect(url_for("index"))
    if not phone.isdigit() or len(phone) != 10:
        flash("Phone number must be 10 digits.", "danger")
        return redirect(url_for("index"))

    db = get_db()
    db.execute(
        "INSERT INTO patients (name, age, gender, phone_number, address) VALUES (?, ?, ?, ?, ?)",
        (name[:50], int(age), gender, phone, address[:200]),
    )
    db.commit()

    flash(f"Patient {name} registered successfully.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()  # delete old db.sqlite (if any) and regenerate it
    app.run(debug=True, use_reloader=False)