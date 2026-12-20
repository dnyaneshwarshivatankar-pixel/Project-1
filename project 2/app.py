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
    conn.executescript(
        """
        CREATE TABLE patients (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT    NOT NULL,
            age     INTEGER NOT NULL,
            gender  TEXT    NOT NULL,
            phone   TEXT    NOT NULL
        );

        CREATE TABLE doctors (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            name           TEXT NOT NULL,
            specialization TEXT NOT NULL
        );

        CREATE TABLE appointments (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL REFERENCES patients(id),
            doctor_id  INTEGER NOT NULL REFERENCES doctors(id),
            date       TEXT    NOT NULL,
            reason     TEXT    NOT NULL
        );
        """
    )
    conn.executemany(
        "INSERT INTO doctors (name, specialization) VALUES (?, ?)",
        [
            ("Dr. Anita Rao", "General Physician"),
            ("Dr. Suresh Patil", "Cardiologist"),
            ("Dr. Meera Kulkarni", "Pediatrician"),
            ("Dr. Rahul Joshi", "Orthopedic"),
        ],
    )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    db = get_db()
    patients = db.execute("SELECT * FROM patients ORDER BY id DESC").fetchall()
    doctors = db.execute("SELECT * FROM doctors ORDER BY name").fetchall()
    appointments = db.execute(
        """
        SELECT a.id, a.date, a.reason,
               p.name AS patient, d.name AS doctor, d.specialization
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors  d ON d.id = a.doctor_id
        ORDER BY a.date, a.id DESC
        """
    ).fetchall()
    return render_template(
        "index.html", patients=patients, doctors=doctors, appointments=appointments
    )


@app.post("/add_patient")
def add_patient():
    name = request.form.get("name", "").strip()
    age = request.form.get("age", "").strip()
    gender = request.form.get("gender", "").strip()
    phone = request.form.get("phone", "").strip()

    if not (name and age and gender and phone):
        flash("All patient fields are required.", "danger")
    elif not age.isdigit() or not 0 <= int(age) <= 120:
        flash("Please enter a valid age (0-120).", "danger")
    elif gender not in ("Male", "Female", "Other"):
        flash("Please select a valid gender.", "danger")
    elif not phone.isdigit() or len(phone) != 10:
        flash("Phone number must be 10 digits.", "danger")
    else:
        db = get_db()
        db.execute(
            "INSERT INTO patients (name, age, gender, phone) VALUES (?, ?, ?, ?)",
            (name[:50], int(age), gender, phone),
        )
        db.commit()
        flash(f"Patient {name} registered.", "success")
    return redirect(url_for("index"))


@app.post("/add_appointment")
def add_appointment():
    patient_id = request.form.get("patient_id", "")
    doctor_id = request.form.get("doctor_id", "")
    date = request.form.get("date", "").strip()
    reason = request.form.get("reason", "").strip()

    if not (patient_id.isdigit() and doctor_id.isdigit() and date and reason):
        flash("All appointment fields are required.", "danger")
        return redirect(url_for("index"))

    db = get_db()
    patient = db.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone()
    doctor = db.execute("SELECT id FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
    if not patient or not doctor:
        flash("Invalid patient or doctor selected.", "danger")
        return redirect(url_for("index"))

    db.execute(
        "INSERT INTO appointments (patient_id, doctor_id, date, reason) VALUES (?, ?, ?, ?)",
        (patient["id"], doctor["id"], date, reason[:200]),
    )
    db.commit()
    flash("Appointment booked.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()  # delete old db.sqlite (if any) and regenerate it
    app.run(debug=True, use_reloader=False)