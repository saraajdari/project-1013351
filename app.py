import os
import secrets
import sqlite3
from datetime import datetime
from flask import Flask, flash, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from helpers import get_db, init_db, login_required, organiser_required

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex()
init_db()


@app.route("/")
@login_required
def index():
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    db = get_db()
    shifts = db.execute(
        """SELECT shifts.*, shifts.places - COUNT(signups.id) AS places_left
           FROM shifts LEFT JOIN signups ON signups.shift_id = shifts.id
           WHERE shifts.date || ' ' || shifts.start_time > ?
           GROUP BY shifts.id
           ORDER BY shifts.date, shifts.start_time""",
        (now,),
    ).fetchall()
    db.close()
    return render_template("index.html", shifts=shifts)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")

        if not username or len(password) < 8:
            flash("Enter a username and a password of 8+ characters.")
        elif password != confirmation:
            flash("Passwords do not match.")
        else:
            db = get_db()
            # The first account becomes the organiser
            count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            role = "organiser" if count == 0 else "volunteer"
            try:
                db.execute(
                    "INSERT INTO users (username, hash, role) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), role),
                )
                db.commit()
                flash("Account created.")
                return redirect("/login")
            except sqlite3.IntegrityError:
                flash("That username is taken.")
            finally:
                db.close()

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        db.close()

        if user is None or not check_password_hash(user["hash"], password):
            flash("Wrong username or password.")
        else:
            session.clear()
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            return redirect("/")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/login")

@app.route("/shifts/new", methods=["GET", "POST"])
@login_required
@organiser_required
def new_shift():
    if request.method == "POST":
        event = request.form.get("event", "").strip()
        date = request.form.get("date", "")
        start = request.form.get("start_time", "")
        end = request.form.get("end_time", "")
        location = request.form.get("location", "").strip()
        places = request.form.get("places", "")

        try:
            start_at = datetime.strptime(f"{date} {start}", "%Y-%m-%d %H:%M")
            end_at = datetime.strptime(f"{date} {end}", "%Y-%m-%d %H:%M")
            places = int(places)
        except ValueError:
            flash("Enter a valid date, times and number of places.")
            return render_template("new_shift.html")

        if not event or not location:
            flash("Enter the event and location.")
        elif start_at <= datetime.now():
            flash("The shift must be in the future.")
        elif end_at <= start_at:
            flash("End time must be after start time.")
        elif places < 1:
            flash("There must be at least 1 place.")
        else:
            db = get_db()
            db.execute(
                """INSERT INTO shifts (event, date, start_time, end_time,
                   location, places, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (event, date, start, end, location, places, session["user_id"]),
            )
            db.commit()
            db.close()
            flash("Shift created.")
            return redirect("/")

    return render_template("new_shift.html")