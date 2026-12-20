import os
import re
import sqlite3
from datetime import date

from flask import Flask, render_template, request, redirect, url_for, flash, g

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db.sqlite")

ROOM_RATES = {"Single": 2500, "Double": 3800, "Deluxe": 5500, "Suite": 8000}
STATUSES = ["Booked", "Checked-in", "Checked-out", "Cancelled"]
PER_PAGE = 5

PHONE_RE = re.compile(r"[6-9]\d{9}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
NAME_RE = re.compile(r"[A-Za-z][A-Za-z .'-]{1,59}")


# ---------- database ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB) as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guest_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT NOT NULL,
                room_type TEXT NOT NULL,
                check_in TEXT NOT NULL,
                check_out TEXT NOT NULL,
                days INTEGER NOT NULL,
                total_cost INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'Booked'
            )"""
        )


# ---------- validation and cost ----------
def validate(form, is_new):
    keys = ("guest_name", "phone", "email", "room_type", "check_in", "check_out", "status")
    d = {k: form.get(k, "").strip() for k in keys}
    if not d["status"]:
        d["status"] = "Booked"
    errors = []

    if not NAME_RE.fullmatch(d["guest_name"]):
        errors.append("Name must be 2 to 60 characters and contain only letters, spaces, . ' or -.")
    if not PHONE_RE.fullmatch(d["phone"]):
        errors.append("Phone number must be 10 digits and start with 6, 7, 8 or 9.")
    if not EMAIL_RE.fullmatch(d["email"]):
        errors.append("Enter a valid email address, for example name@example.com.")
    if d["room_type"] not in ROOM_RATES:
        errors.append("Choose a valid room type.")
    if d["status"] not in STATUSES:
        errors.append("Choose a valid status.")

    days = cost = None
    try:
        ci = date.fromisoformat(d["check_in"])
        co = date.fromisoformat(d["check_out"])
    except ValueError:
        errors.append("Enter valid check-in and check-out dates.")
    else:
        if co <= ci:
            errors.append("Check-out must be after check-in.")
        elif is_new and ci < date.today():
            errors.append("Check-in cannot be in the past.")
        else:
            days = (co - ci).days
            if d["room_type"] in ROOM_RATES:
                cost = days * ROOM_RATES[d["room_type"]]  # automatic total cost
    return d, days, cost, errors


# ---------- views ----------
def render_index(form=None, errors=None, edit_id=None, status_code=200):
    db = get_db()
    q = request.args.get("q", "").strip()
    room_type = request.args.get("room_type", "").strip()
    status = request.args.get("status", "").strip()
    page = request.args.get("page", 1, type=int)

    if edit_id is None:
        edit_id = request.args.get("edit", type=int)
    if edit_id and form is None:
        row = db.execute("SELECT * FROM bookings WHERE id = ?", (edit_id,)).fetchone()
        if row is None:
            flash("That booking no longer exists.", "warning")
            return redirect(url_for("index"))
        form = dict(row)

    where, params = [], []
    if q:
        where.append("(guest_name LIKE ? OR phone LIKE ? OR email LIKE ?)")
        params += [f"%{q}%"] * 3
    if room_type:
        where.append("room_type = ?")
        params.append(room_type)
    if status:
        where.append("status = ?")
        params.append(status)
    clause = "WHERE " + " AND ".join(where) if where else ""

    total = db.execute(f"SELECT COUNT(*) FROM bookings {clause}", params).fetchone()[0]
    pages = max(1, -(-total // PER_PAGE))
    page = min(max(page, 1), pages)
    rows = db.execute(
        f"SELECT * FROM bookings {clause} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [PER_PAGE, (page - 1) * PER_PAGE],
    ).fetchall()

    html = render_template(
        "index.html",
        bookings=rows,
        form=form or {},
        errors=errors or [],
        edit_id=edit_id,
        rates=ROOM_RATES,
        statuses=STATUSES,
        today=date.today().isoformat(),
        page=page,
        pages=pages,
        total=total,
        args={"q": q, "room_type": room_type, "status": status},
    )
    return html, status_code


@app.route("/")
def index():
    return render_index()


@app.route("/add", methods=["POST"])
def add():
    d, days, cost, errors = validate(request.form, is_new=True)
    if errors:
        return render_index(form=d, errors=errors, status_code=400)
    get_db().execute(
        """INSERT INTO bookings
           (guest_name, phone, email, room_type, check_in, check_out, days, total_cost, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (d["guest_name"], d["phone"], d["email"], d["room_type"],
         d["check_in"], d["check_out"], days, cost, d["status"]),
    ).connection.commit()
    flash(f"Booking added. Total cost: ₹{cost:,} for {days} night(s).", "success")
    return redirect(url_for("index"))


@app.route("/update/<int:id>", methods=["POST"])
def update(id):
    d, days, cost, errors = validate(request.form, is_new=False)
    if errors:
        return render_index(form=d, errors=errors, edit_id=id, status_code=400)
    db = get_db()
    db.execute(
        """UPDATE bookings SET guest_name=?, phone=?, email=?, room_type=?,
           check_in=?, check_out=?, days=?, total_cost=?, status=? WHERE id=?""",
        (d["guest_name"], d["phone"], d["email"], d["room_type"],
         d["check_in"], d["check_out"], days, cost, d["status"], id),
    )
    db.commit()
    flash(f"Booking updated. New total cost: ₹{cost:,}.", "success")
    return redirect(url_for("index"))


@app.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    db = get_db()
    db.execute("DELETE FROM bookings WHERE id = ?", (id,))
    db.commit()
    flash("Booking deleted.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
def dashboard():
    db = get_db()
    stats = db.execute(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(CASE WHEN status != 'Cancelled' THEN total_cost END), 0) AS revenue,
                  COALESCE(ROUND(AVG(days), 1), 0) AS avg_days,
                  COALESCE(SUM(status = 'Checked-in'), 0) AS active
           FROM bookings"""
    ).fetchone()
    by_room = db.execute(
        """SELECT room_type, COUNT(*) AS c, COALESCE(SUM(total_cost), 0) AS r
           FROM bookings WHERE status != 'Cancelled' GROUP BY room_type"""
    ).fetchall()
    by_status = db.execute("SELECT status, COUNT(*) AS c FROM bookings GROUP BY status").fetchall()
    monthly = db.execute(
        """SELECT substr(check_in, 1, 7) AS m, SUM(total_cost) AS r
           FROM bookings WHERE status != 'Cancelled' GROUP BY m ORDER BY m"""
    ).fetchall()

    return render_template(
        "dashboard.html",
        stats=stats,
        room_labels=[r["room_type"] for r in by_room],
        room_counts=[r["c"] for r in by_room],
        room_revenue=[r["r"] for r in by_room],
        status_labels=[r["status"] for r in by_status],
        status_counts=[r["c"] for r in by_status],
        month_labels=[r["m"] for r in monthly],
        month_revenue=[r["r"] for r in monthly],
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)