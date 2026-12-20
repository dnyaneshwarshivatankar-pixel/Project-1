import os
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, g

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.sqlite")

app = Flask(__name__)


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
        CREATE TABLE students (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    students = get_db().execute("SELECT id, name FROM students ORDER BY id DESC").fetchall()
    return render_template("index.html", students=students)


@app.post("/save")
def save():
    name = request.form.get("name", "").strip()
    if name:
        db = get_db()
        db.execute("INSERT INTO students (name) VALUES (?)", (name[:50],))
        db.commit()
    return redirect(url_for("index"))


@app.post("/update/<int:student_id>")
def update(student_id):
    name = request.form.get("name", "").strip()
    if name:
        db = get_db()
        db.execute("UPDATE students SET name = ? WHERE id = ?", (name[:50], student_id))
        db.commit()
    return redirect(url_for("index"))


@app.post("/delete/<int:student_id>")
def delete(student_id):
    db = get_db()
    db.execute("DELETE FROM students WHERE id = ?", (student_id,))
    db.commit()
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()  # delete old db.sqlite (if any) and regenerate it
    app.run(debug=True, use_reloader=False)