import os
import secrets
import sqlite3
from datetime import datetime
from flask import Flask, flash, redirect, render_template, request, session, abort
from werkzeug.security import check_password_hash, generate_password_hash
from helpers import get_db, init_db, login_required, organiser_required, check_shift, shifts_overlap, merge_sort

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
    values = None
    if request.method == "POST":
        values, error = check_shift(request.form)
        if error:
            flash(error)
        else:
            db = get_db()
            db.execute(
                """INSERT INTO shifts (event, date, start_time, end_time,
                   location, places, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (*values.values(), session["user_id"]),
            )
            db.commit()
            db.close()
            flash("Shift created.")
            return redirect("/")
    return render_template("new_shift.html", shift=values)


@app.route("/shifts/<int:shift_id>/edit", methods=["GET", "POST"])
@login_required
@organiser_required
def edit_shift(shift_id):
    db = get_db()
    shift = db.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
    if shift is None:
        db.close()
        abort(404)

    if request.method == "POST":
        shift, error = check_shift(request.form)
        taken = db.execute(
            "SELECT COUNT(*) FROM signups WHERE shift_id = ?", (shift_id,)
        ).fetchone()[0]
        if not error and int(shift["places"]) < taken:
            error = f"{taken} volunteers have already signed up."
        if not error:
            # Other shifts of the volunteers who joined this one
            others = db.execute(
                """SELECT shifts.* FROM shifts
                   JOIN signups ON signups.shift_id = shifts.id
                   WHERE shifts.id != ? AND signups.user_id IN
                     (SELECT user_id FROM signups WHERE shift_id = ?)""",
                (shift_id, shift_id),
            ).fetchall()
            for other in others:
                if shifts_overlap(shift, other):
                    error = "This time clashes with a volunteer's other shift."
        if error:
            flash(error)
        else:
            db.execute(
                """UPDATE shifts SET event = ?, date = ?, start_time = ?,
                   end_time = ?, location = ?, places = ? WHERE id = ?""",
                (*shift.values(), shift_id),
            )
            db.commit()
            db.close()
            flash("Shift updated.")
            return redirect("/")

    db.close()
    return render_template("new_shift.html", shift=shift)


@app.route("/shifts/<int:shift_id>/delete", methods=["POST"])
@login_required
@organiser_required
def delete_shift(shift_id):
    db = get_db()
    db.execute("DELETE FROM shifts WHERE id = ?", (shift_id,))
    db.commit()
    db.close()
    flash("Shift deleted.")
    return redirect("/")

@app.route("/signup/<int:shift_id>", methods=["POST"])
@login_required
def signup(shift_id):
    if session.get("role") != "volunteer":
        abort(403)

    db = get_db()
    shift = db.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
    if shift is None:
        db.close()
        abort(404)

    # How many people have signed up for this shift
    taken = db.execute(
        "SELECT COUNT(*) FROM signups WHERE shift_id = ?", (shift_id,)
    ).fetchone()[0]

    # All the shifts this volunteer already has
    my_shifts = db.execute(
        """SELECT shifts.* FROM shifts
           JOIN signups ON signups.shift_id = shifts.id
           WHERE signups.user_id = ?""",
        (session["user_id"],),
    ).fetchall()

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    error = None

        # CHECK 1: the shift has already started
    if shift["date"] + " " + shift["start_time"] <= now:
        error = "This shift has already started."

    # CHECK 2: the shift is full
    elif taken >= shift["places"]:
        error = "This shift is full."

    # CHECK 3: it clashes with one of my shifts
    else:
        for other in my_shifts:
            if shifts_overlap(shift, other):
                error = "This overlaps a shift you already have."

    if error:
        flash(error)
    else:
        db.execute(
            "INSERT INTO signups (user_id, shift_id) VALUES (?, ?)",
            (session["user_id"], shift_id),
        )
        db.commit()
        flash("You are signed up!")

    db.close()
    return redirect("/")

@app.route("/my-shifts")
@login_required
def my_shifts():
    db = get_db()
    shifts = db.execute(
        """SELECT shifts.* FROM shifts
           JOIN signups ON signups.shift_id = shifts.id
           WHERE signups.user_id = ?
           ORDER BY shifts.date, shifts.start_time""",
        (session["user_id"],),
    ).fetchall()
    db.close()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    return render_template("my_shifts.html", shifts=shifts, now=now)


@app.route("/cancel/<int:shift_id>", methods=["POST"])
@login_required
def cancel(shift_id):
    db = get_db()
    shift = db.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    if shift is None or shift["date"] + " " + shift["start_time"] <= now:
        flash("You can't cancel this shift.")
    else:
        db.execute("DELETE FROM signups WHERE user_id = ? AND shift_id = ?",
                   (session["user_id"], shift_id))
        db.commit()
        flash("Signup cancelled.")

    db.close()
    return redirect("/my-shifts")

@app.route("/leaderboard")
@login_required
def leaderboard():
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    db = get_db()
    rows = db.execute(
        """SELECT users.username,
             SUM(strftime('%s', shifts.end_time)
                 - strftime('%s', shifts.start_time)) / 3600.0 AS hours
           FROM users
           JOIN signups ON signups.user_id = users.id
           JOIN shifts ON shifts.id = signups.shift_id
           WHERE shifts.date || ' ' || shifts.end_time <= ?
           GROUP BY users.id""",
        (now,),
    ).fetchall()
    db.close()
    return render_template("leaderboard.html", people=merge_sort(rows))