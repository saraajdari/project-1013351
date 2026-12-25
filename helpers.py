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