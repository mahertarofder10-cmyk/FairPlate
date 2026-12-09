# database.py - connects to the SQLite database and creates the tables
import sqlite3
from datetime import date, timedelta
from flask import g
from werkzeug.security import generate_password_hash

DATABASE = "fairplate.db"


def get_db():
    # Open the database once per request and reuse it
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row  # lets us use row["name"]
    return g.db


def close_db(error=None):
    # Close the database at the end of each request
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    # Create all tables if they do not exist yet
    db = sqlite3.connect(DATABASE)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'recipient'
    );

    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        expiry_date TEXT,
        size TEXT
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'Ordered',
        pickup_code TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders (id),
        FOREIGN KEY (item_id) REFERENCES items (id)
    );
    """)

    # Demo staff and admin accounts for testing (change passwords before real use)
    demo_users = [
        ("Staff Demo", "staff@fairplate.com", "staff123", "staff"),
        ("Admin Demo", "admin@fairplate.com", "admin123", "admin"),
    ]
    for name, email, password, role in demo_users:
        db.execute(
            "INSERT OR IGNORE INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (name, email, generate_password_hash(password), role),
        )
    # Demo stock so the app can be tested (only added when the items table is empty)
    if db.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
        today = date.today()
        demo_items = [
            ("Rice 1kg", "Food", 20, (today + timedelta(days=60)).isoformat(), None),
            ("Pasta 500g", "Food", 15, (today + timedelta(days=90)).isoformat(), None),
            ("Milk 1L", "Food", 4, (today + timedelta(days=2)).isoformat(), None),
            ("Bread", "Food", 6, (today - timedelta(days=1)).isoformat(), None),
            ("Winter coat", "Clothes", 3, None, "M"),
            ("Gloves", "Clothes", 10, None, "S"),
        ]
        db.executemany(
            "INSERT INTO items (name, category, quantity, expiry_date, size) VALUES (?, ?, ?, ?, ?)",
            demo_items,
        )
    db.commit()
    db.close()