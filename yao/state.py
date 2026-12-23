"""Local settings, task history, local accounts and device permissions."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


class StateStore:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "state.sqlite3"
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY, created TEXT NOT NULL, kind TEXT NOT NULL,
                destination TEXT NOT NULL, status TEXT NOT NULL, files INTEGER NOT NULL,
                bytes INTEGER NOT NULL, seconds REAL NOT NULL, message TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                kdf_params TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS device_permissions (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                device_id TEXT NOT NULL,
                scope TEXT NOT NULL,
                path TEXT NOT NULL,
                granted_at TEXT NOT NULL,
                UNIQUE(username, device_id, scope, path)
            )""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def setting(self, key, default=""):
        with self.connect() as db:
            row = db.execute(
                "SELECT value FROM settings WHERE key=?", (key,)
            ).fetchone()
        return json.loads(row[0]) if row else default

    def save_settings(self, settings):
        with self.connect() as db:
            db.executemany(
                "INSERT OR REPLACE INTO settings(key,value) VALUES (?,?)",
                [(k, json.dumps(v)) for k, v in settings.items()],
            )

    def record(
        self,
        *,
        kind,
        destination,
        status,
        files=0,
        byte_count=0,
        seconds=0.0,
        message="",
    ):
        with self.connect() as db:
            db.execute(
                "INSERT INTO history(created,kind,destination,status,files,bytes,seconds,message) VALUES (?,?,?,?,?,?,?,?)",
                (
                    datetime.now().astimezone().isoformat(timespec="seconds"),
                    kind,
                    str(destination),
                    status,
                    files,
                    byte_count,
                    seconds,
                    message,
                ),
            )

    def history(self):
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute("SELECT * FROM history ORDER BY id DESC")
            ]

    def has_users(self) -> bool:
        with self.connect() as db:
            row = db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        return row is not None

    def get_user(self, username: str) -> dict | None:
        normalized = username.strip().casefold()
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM users WHERE username=?", (normalized,)
            ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["kdf_params"] = json.loads(data["kdf_params"])
        return data

    def create_user(
        self,
        username: str,
        password_salt: str,
        password_hash: str,
        kdf_params: dict,
    ) -> dict:
        normalized = username.strip().casefold()
        created_at = datetime.now().astimezone().isoformat(timespec="seconds")
        with self.connect() as db:
            db.execute(
                """INSERT INTO users(username, password_salt, password_hash, kdf_params, created_at)
                VALUES (?,?,?,?,?)""",
                (
                    normalized,
                    password_salt,
                    password_hash,
                    json.dumps(kdf_params),
                    created_at,
                ),
            )
        return self.get_user(normalized)

    def update_user_password(
        self,
        username: str,
        password_salt: str,
        password_hash: str,
        kdf_params: dict,
    ) -> None:
        normalized = username.strip().casefold()
        with self.connect() as db:
            db.execute(
                """UPDATE users
                SET password_salt=?, password_hash=?, kdf_params=?
                WHERE username=?""",
                (
                    password_salt,
                    password_hash,
                    json.dumps(kdf_params),
                    normalized,
                ),
            )

    def grant_device_permissions(
        self, username: str, device_id: str, grants: list[tuple[str, str]]
    ) -> None:
        normalized = username.strip().casefold()
        granted_at = datetime.now().astimezone().isoformat(timespec="seconds")
        with self.connect() as db:
            db.executemany(
                """INSERT OR REPLACE INTO device_permissions(
                    username, device_id, scope, path, granted_at
                ) VALUES (?,?,?,?,?)""",
                [
                    (normalized, device_id, scope, path, granted_at)
                    for scope, path in grants
                ],
            )

    def list_device_permissions(
        self, username: str, device_id: str | None = None
    ) -> list[dict]:
        normalized = username.strip().casefold()
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            if device_id is None:
                rows = db.execute(
                    "SELECT * FROM device_permissions WHERE username=? ORDER BY granted_at DESC",
                    (normalized,),
                ).fetchall()
            else:
                rows = db.execute(
                    """SELECT * FROM device_permissions
                    WHERE username=? AND device_id=?
                    ORDER BY granted_at DESC""",
                    (normalized, device_id),
                ).fetchall()
        return [dict(row) for row in rows]

    def revoke_device_permissions(
        self, username: str, device_id: str | None = None
    ) -> None:
        normalized = username.strip().casefold()
        with self.connect() as db:
            if device_id is None:
                db.execute(
                    "DELETE FROM device_permissions WHERE username=?", (normalized,)
                )
            else:
                db.execute(
                    "DELETE FROM device_permissions WHERE username=? AND device_id=?",
                    (normalized, device_id),
                )
