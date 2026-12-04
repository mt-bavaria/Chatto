import sqlite3
import hashlib
import hmac
import secrets
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "chatto.db")

ITERATIONS = 600_000


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)


def validate_username(username):
    if not 3 <= len(username) <= 15:
        return False, (
            "Der Benutzername muss 3 bis 15 Zeichen lang sein."
        )

    if not username.replace("_", "").isalnum():
        return False, (
            "Erlaubt sind Buchstaben, Zahlen und Unterstriche."
        )

    return True, ""


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        ITERATIONS
    ).hex()


def register_user(username, password):
    username = username.strip()

    valid, error = validate_username(username)

    if not valid:
        return False, error

    if len(password) < 5:
        return False, (
            "Das Passwort muss mindestens 5 Zeichen lang sein."
        )

    salt = secrets.token_bytes(16).hex()
    password_hash = hash_password(password, salt)

    try:
        with get_connection() as connection:
            connection.execute(
                """
                INSERT INTO users (
                    username,
                    password_hash,
                    salt
                )
                VALUES (?, ?, ?)
                """,
                (username, password_hash, salt)
            )

        return True, "Dein Konto wurde erstellt."

    except sqlite3.IntegrityError:
        return False, "Dieser Benutzername ist bereits vergeben."

    except sqlite3.Error:
        return False, (
            "Die Datenbank konnte nicht aktualisiert werden."
        )


def login_user(username, password):
    username = username.strip()

    try:
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT username, password_hash, salt
                FROM users
                WHERE username = ?
                """,
                (username,)
            ).fetchone()

        if row is None:
            return False, (
                "Benutzername oder Passwort ist falsch."
            )

        stored_username, stored_hash, salt = row
        attempted_hash = hash_password(password, salt)

        if not hmac.compare_digest(
            attempted_hash,
            stored_hash
        ):
            return False, (
                "Benutzername oder Passwort ist falsch."
            )

        return True, stored_username

    except sqlite3.Error:
        return False, (
            "Die Datenbank konnte nicht gelesen werden."
        )


def delete_user(username, password):
    username = username.strip()

    if not username or not password:
        return False, (
            "Benutzername und Passwort müssen angegeben werden."
        )

    try:
        with get_connection() as connection:
            row = connection.execute(
                """
                SELECT password_hash, salt
                FROM users
                WHERE username = ?
                """,
                (username,)
            ).fetchone()

            if row is None:
                return False, "Benutzer wurde nicht gefunden."

            stored_hash, salt = row
            attempted_hash = hash_password(password, salt)

            if not hmac.compare_digest(
                attempted_hash,
                stored_hash
            ):
                return False, "Das Passwort ist falsch."

            connection.execute(
                """
                DELETE FROM users
                WHERE username = ?
                """,
                (username,)
            )

        return True, "Benutzer wurde erfolgreich gelöscht."

    except sqlite3.Error:
        return False, (
            "Der Benutzer konnte nicht gelöscht werden."
        )


initialize_database()