"""
Persistence, via Python's built-in sqlite3 -- a real file-backed database
that survives a restart, which is the actual point of this layer: the
original prototype's "live campaigns" lived in a JavaScript array that
reset every page reload. No ORM here on purpose (SQLAlchemy isn't
available in this environment); raw SQL over sqlite3 is a completely
normal, production-reasonable choice for a service this size, and the
schema is simple enough that an ORM wouldn't buy much. Swapping to
Postgres later would mean changing this module's connection and a handful
of SQL dialect quirks, not a redesign.
"""

import sqlite3
import json
import os
import threading

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "platform.db")
_lock = threading.Lock()


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS campaigns (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        campaign_id TEXT UNIQUE NOT NULL,
        business_id TEXT NOT NULL,
        business_name TEXT NOT NULL,
        channel_id TEXT NOT NULL,
        channel_name TEXT NOT NULL,
        channel_type TEXT NOT NULL,
        current_daily_budget INTEGER NOT NULL,
        max_daily_budget INTEGER NOT NULL,
        creative_options TEXT NOT NULL,
        current_creative TEXT NOT NULL,
        baseline_value REAL NOT NULL,
        live_value REAL NOT NULL,
        execution_mode TEXT NOT NULL DEFAULT 'recommend_only',
        activation_partner TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        business_id TEXT,
        display_name TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS business_settings (
        business_id TEXT PRIMARY KEY,
        spike_threshold_pct REAL,
        drop_threshold_pct REAL,
        severe_drop_threshold_pct REAL,
        max_auto_boost_pct REAL,
        max_auto_cut_pct REAL,
        target_age_min INTEGER,
        target_age_max INTEGER,
        target_genders TEXT
    );

    CREATE TABLE IF NOT EXISTS decisions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        campaign_id TEXT NOT NULL,
        ts TEXT NOT NULL DEFAULT (datetime('now')),
        situation TEXT NOT NULL,
        deviation_pct REAL NOT NULL,
        budget_action TEXT NOT NULL,
        new_budget INTEGER NOT NULL,
        review_required INTEGER NOT NULL,
        budget_note TEXT NOT NULL,
        creative_action TEXT NOT NULL,
        new_creative TEXT NOT NULL,
        live_value REAL NOT NULL,
        baseline_value REAL NOT NULL,
        FOREIGN KEY (campaign_id) REFERENCES campaigns (campaign_id)
    );
    """)

    # CREATE TABLE IF NOT EXISTS won't add columns to a table that already
    # exists, so a database created before demographic targeting shipped
    # needs them added explicitly. Cheap enough to check on every boot, and
    # it means an existing platform.db keeps its campaign history instead of
    # having to be deleted and reseeded.
    _add_missing_columns(conn, "business_settings", {
        "target_age_min": "INTEGER",
        "target_age_max": "INTEGER",
        "target_genders": "TEXT",
    })

    conn.commit()
    conn.close()


def _add_missing_columns(conn, table, columns):
    existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, coltype in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {coltype}")


def reset_db():
    """Wipe and recreate -- used by seed.py so demo restarts are clean."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()


def dict_row(row):
    d = dict(row)
    if "creative_options" in d and isinstance(d["creative_options"], str):
        d["creative_options"] = json.loads(d["creative_options"])
    return d


def with_lock(fn):
    def wrapper(*args, **kwargs):
        with _lock:
            return fn(*args, **kwargs)
    return wrapper
