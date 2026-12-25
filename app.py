import os
import secrets
import sqlite3

from flask import Flask, flash, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from helpers import get_db, init_db, login_required

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex()
init_db()


@app.route("/")
@login_required
def index():
    return render_template("index.html")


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