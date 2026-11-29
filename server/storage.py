import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATA = Path(os.getenv("STUDIO_DATA", "data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
DATABASE = DATA / "studio.sqlite3"


@contextmanager
def database(write=False):
    db = sqlite3.connect(DATABASE, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()


def initialize():
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL);
            CREATE TABLE IF NOT EXISTS codes (email TEXT PRIMARY KEY, digest TEXT NOT NULL,
                expires INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sends (email TEXT NOT NULL, address TEXT NOT NULL, at INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS sends_time ON sends(at);
            CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                digest TEXT NOT NULL UNIQUE, expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS games (slug TEXT PRIMARY KEY, owner INTEGER REFERENCES users(id),
                template TEXT NOT NULL, title TEXT NOT NULL, config TEXT NOT NULL, created INTEGER NOT NULL);
        """)
        db.executemany("INSERT OR IGNORE INTO games VALUES (?,NULL,?,?,?,0)", [
            ("gem-hunter-match", "gem-hunter-match", "Gem Hunter Match", "{}"),
            ("one-million-breaks", "one-million-breaks", "One Million Breaks", "{}"),
            ("color-switch", "color-switch", "Color Switch", "{}"),
            ("trash-dash", "trash-dash", "Trash Dash", "{}"),
        ])
