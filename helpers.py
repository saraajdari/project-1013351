from functools import wraps
from flask import abort, redirect, session

import sqlite3


def get_db():
    """Open a connection to the database."""
    db = sqlite3.connect("shifts.db")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    """Create the tables if they don't exist yet."""
    db = get_db()
    with open("schema.sql") as file:
        db.executescript(file.read())
    db.close()

def login_required(f):
    """Send visitors who aren't logged in to the login page."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated_function

def organiser_required(f):
    """Block anyone who isn't an organiser."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("role") != "organiser":
            abort(403)
        return f(*args, **kwargs)
    return decorated_function