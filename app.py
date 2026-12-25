import os
import secrets
import sqlite3

from flask import Flask, flash, redirect, render_template, request
from werkzeug.security import generate_password_hash

from helpers import get_db, init_db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex()
init_db()


@app.route("/")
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
                return redirect("/")
            except sqlite3.IntegrityError:
                flash("That username is taken.")
            finally:
                db.close()

    return render_template("register.html")