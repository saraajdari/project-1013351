from datetime import datetime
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

def check_shift(form):
    """Read the shift form. Return the values and an error message (or None)."""
    values = {name: form.get(name, "").strip() for name in
              ["event", "date", "start_time", "end_time", "location", "places"]}
    try:
        start = datetime.strptime(f"{values['date']} {values['start_time']}", "%Y-%m-%d %H:%M")
        end = datetime.strptime(f"{values['date']} {values['end_time']}", "%Y-%m-%d %H:%M")
        places = int(values["places"])
    except ValueError:
        return values, "Enter a valid date, times and number of places."

    if not values["event"] or not values["location"]:
        return values, "Enter the event and location."
    if start <= datetime.now():
        return values, "The shift must be in the future."
    if end <= start:
        return values, "End time must be after start time."
    if places < 1:
        return values, "There must be at least 1 place."
    return values, None

def shifts_overlap(a, b):
    """Return True if shifts a and b overlap."""
    if a["date"] != b["date"]:
        return False
    return a["start_time"] < b["end_time"] and a["end_time"] > b["start_time"]

def merge_sort(people):
    """Sort people by hours, most first."""
    if len(people) <= 1:
        return people

    middle = len(people) // 2
    left = merge_sort(people[:middle])
    right = merge_sort(people[middle:])

    result = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if left[i]["hours"] >= right[j]["hours"]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    return result + left[i:] + right[j:]