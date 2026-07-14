# database/database.py

import sqlite3

import os
import sys

if getattr(sys, 'frozen', False):
    # Running as .exe — save database next to the .exe file
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # Running from VS Code / terminal
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    BASE_DIR = os.path.dirname(BASE_DIR)  # go up from database/ to project root

DB_PATH = os.path.join(BASE_DIR, "eeg_dashboard.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            full_name TEXT,
            age INTEGER,
            gender TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            protocol TEXT,
            date TEXT,
            notes TEXT,
            report_path TEXT
        )
    """)
    conn.commit()

    # ── Safe migrations: add new columns if they don't exist yet ──────────
    _add_column_if_missing(cur, "users", "baseline_iapf", "REAL")
    _add_column_if_missing(cur, "sessions", "iapf", "REAL")
    _add_column_if_missing(cur, "sessions", "raw_csv_path", "TEXT")
    _add_column_if_missing(cur, "sessions", "duration_secs", "INTEGER")
    _add_column_if_missing(cur, "sessions", "params_json", "TEXT")
    conn.commit()
    conn.close()


def _add_column_if_missing(cur, table, column, coltype):
    cur.execute(f"PRAGMA table_info({table})")
    existing = [row[1] for row in cur.fetchall()]
    if column not in existing:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")


def register_user(username, password, role, full_name="", age=None, gender=""):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (username, password, role, full_name, age, gender) VALUES (?, ?, ?, ?, ?, ?)",
            (username, password, role, full_name, age, gender)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def login_user(username, password):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT username, role, full_name, age, gender FROM users WHERE username=? AND password=?",
        (username, password)
    )
    row = cur.fetchone()
    conn.close()
    return row


def get_user_profile(username):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT full_name, age, gender, role FROM users WHERE username=?", (username,))
    row = cur.fetchone()
    conn.close()
    return row


# ── NEW: person-specific baseline IAPF ──────────────────────────────────────

def update_user_baseline_iapf(username, iapf):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE users SET baseline_iapf=? WHERE username=?", (iapf, username))
    conn.commit()
    conn.close()


def get_user_baseline_iapf(username):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT baseline_iapf FROM users WHERE username=?", (username,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row and row[0] is not None else None


# ── Sessions (now with iapf, raw_csv_path, duration, params snapshot) ──────

def add_session(username, protocol, date, notes="", report_path="",
                 iapf=None, raw_csv_path="", duration_secs=0, params_json=""):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO sessions
           (username, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (username, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json)
    )
    conn.commit()
    conn.close()


def get_user_sessions(username):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """SELECT id, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json
           FROM sessions WHERE username=? ORDER BY id DESC""",
        (username,)
    )
    rows = cur.fetchall()
    conn.close()
    return rows