"""Local settings, task history, local accounts and device permissions."""

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


class StateStore:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "state.sqlite3"
        self._harden_permissions()
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY, created TEXT NOT NULL, kind TEXT NOT NULL,
                destination TEXT NOT NULL, status TEXT NOT NULL, files INTEGER NOT NULL,
                bytes INTEGER NOT NULL, seconds REAL NOT NULL, message TEXT NOT NULL,
                session_name TEXT NOT NULL DEFAULT '',
                app_version TEXT NOT NULL DEFAULT '',
                device_id TEXT NOT NULL DEFAULT '',
                username TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT '',
                task_status TEXT NOT NULL DEFAULT '',
                verification_status TEXT NOT NULL DEFAULT '',
                skipped INTEGER NOT NULL DEFAULT 0,
                failed INTEGER NOT NULL DEFAULT 0,
                warnings TEXT NOT NULL DEFAULT '[]'
            )""")
            self._ensure_history_columns(db)
            self._backfill_legacy_history(db)
            db.execute("""CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                kdf_params TEXT NOT NULL,
                created_at TEXT NOT NULL,
                auth_provider TEXT NOT NULL DEFAULT 'local',
                oauth_issuer TEXT NOT NULL DEFAULT '',
                oauth_sub TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                email_verified INTEGER NOT NULL DEFAULT 0,
                display_name TEXT NOT NULL DEFAULT ''
            )""")
            self._ensure_user_columns(db)
            db.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_oauth_identity "
                "ON users(oauth_issuer, oauth_sub) "
                "WHERE oauth_issuer != '' AND oauth_sub != ''"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS device_permissions (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                device_id TEXT NOT NULL,
                scope TEXT NOT NULL,
                path TEXT NOT NULL,
                granted_at TEXT NOT NULL,
                UNIQUE(username, device_id, scope, path)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS login_attempts (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                source_key TEXT NOT NULL,
                attempted_at INTEGER NOT NULL
            )""")
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_login_attempts_lookup "
                "ON login_attempts(username, source_key, attempted_at)"
            )
        self._harden_permissions()

    def _harden_permissions(self) -> None:
        """Restrict state directory and SQLite files to owner-only on POSIX hosts."""
        if os.name != "posix":
            return
        try:
            if self.directory.exists():
                os.chmod(self.directory, 0o700)
        except OSError:
            pass
        for suffix in ("", "-wal", "-shm", "-journal"):
            candidate = Path(f"{self.path}{suffix}")
            try:
                if candidate.exists() and not candidate.is_symlink():
                    os.chmod(candidate, 0o600)
            except OSError:
                pass

    @staticmethod
    def _local_iso_timestamp() -> str:
        return datetime.now().astimezone().isoformat(timespec="seconds")

    @staticmethod
    def _normalize_source_key(source_key: str) -> str:
        cleaned = (source_key or "").strip().casefold()
        if not cleaned or cleaned in {"127.0.0.1", "localhost", "::1"}:
            return "local"
        return cleaned

    @staticmethod
    def _ensure_history_columns(db: sqlite3.Connection) -> None:
        existing = {
            row[1] for row in db.execute("PRAGMA table_info(history)").fetchall()
        }
        required = (
            ("session_name", "TEXT NOT NULL DEFAULT ''"),
            ("app_version", "TEXT NOT NULL DEFAULT ''"),
            ("device_id", "TEXT NOT NULL DEFAULT ''"),
            ("username", "TEXT NOT NULL DEFAULT ''"),
            ("source", "TEXT NOT NULL DEFAULT ''"),
            ("task_status", "TEXT NOT NULL DEFAULT ''"),
            ("verification_status", "TEXT NOT NULL DEFAULT ''"),
            ("skipped", "INTEGER NOT NULL DEFAULT 0"),
            ("failed", "INTEGER NOT NULL DEFAULT 0"),
            ("warnings", "TEXT NOT NULL DEFAULT '[]'"),
        )
        for col_name, col_def in required:
            if col_name not in existing:
                db.execute(f"ALTER TABLE history ADD COLUMN {col_name} {col_def}")

    @staticmethod
    def _backfill_legacy_history(db: sqlite3.Connection) -> None:
        """Populate split task/verification statuses for pre-1C rows without rewriting history."""
        db.execute(
            """UPDATE history
            SET task_status = CASE
                WHEN status IN ('success', 'partial_success', 'failed', 'cancelled') THEN status
                ELSE 'failed'
            END
            WHERE task_status = ''"""
        )
        db.execute(
            """UPDATE history
            SET verification_status = CASE
                WHEN kind = 'restore' AND task_status IN ('success', 'partial_success')
                    THEN 'legacy_unverified'
                ELSE 'not_verified'
            END
            WHERE verification_status = ''"""
        )

    @staticmethod
    def _ensure_user_columns(db: sqlite3.Connection) -> None:
        existing = {
            row[1] for row in db.execute("PRAGMA table_info(users)").fetchall()
        }
        required = (
            ("auth_provider", "TEXT NOT NULL DEFAULT 'local'"),
            ("oauth_issuer", "TEXT NOT NULL DEFAULT ''"),
            ("oauth_sub", "TEXT NOT NULL DEFAULT ''"),
            ("email", "TEXT NOT NULL DEFAULT ''"),
            ("email_verified", "INTEGER NOT NULL DEFAULT 0"),
            ("display_name", "TEXT NOT NULL DEFAULT ''"),
        )
        for col_name, col_def in required:
            if col_name not in existing:
                db.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")
        db.execute(
            """UPDATE users
            SET auth_provider = 'google',
                email = CASE WHEN email = '' THEN substr(username, 8) ELSE email END
            WHERE username LIKE 'google:%' AND auth_provider = 'local'"""
        )

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db
        finally:
            db.close()
            self._harden_permissions()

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
        status=None,
        files=0,
        byte_count=0,
        seconds=0.0,
        message="",
        session_name="",
        app_version="",
        device_id="",
        username="",
        source="",
        task_status=None,
        verification_status=None,
        skipped=0,
        failed=0,
        warnings=None,
    ):
        resolved_task = task_status or status or "failed"
        resolved_status = status or resolved_task
        resolved_verify = verification_status or "not_verified"
        serialized_warnings = json.dumps(list(warnings or []), ensure_ascii=False)
        with self.connect() as db:
            db.execute(
                """INSERT INTO history(
                    created, kind, destination, status, files, bytes, seconds, message,
                    session_name, app_version, device_id, username, source,
                    task_status, verification_status, skipped, failed, warnings
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    self._local_iso_timestamp(),
                    kind,
                    str(destination),
                    resolved_status,
                    int(files),
                    int(byte_count),
                    float(seconds),
                    message,
                    session_name,
                    app_version,
                    device_id,
                    username,
                    str(source),
                    resolved_task,
                    resolved_verify,
                    int(skipped),
                    int(failed),
                    serialized_warnings,
                ),
            )

    def history(self):
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            rows = []
            for row in db.execute("SELECT * FROM history ORDER BY id DESC"):
                item = dict(row)
                raw_warnings = item.get("warnings", "[]")
                try:
                    parsed_warnings = json.loads(raw_warnings) if raw_warnings else []
                    item["warnings"] = (
                        list(parsed_warnings)
                        if isinstance(parsed_warnings, list)
                        else [str(parsed_warnings)]
                    )
                except ValueError:
                    item["warnings"] = [str(raw_warnings)] if raw_warnings else []
                rows.append(item)
            return rows

    def has_users(self) -> bool:
        with self.connect() as db:
            row = db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        return row is not None

    @staticmethod
    def _hydrate_user_row(row: sqlite3.Row | None) -> dict | None:
        if not row:
            return None
        data = dict(row)
        data["kdf_params"] = json.loads(data["kdf_params"])
        data["email_verified"] = bool(data.get("email_verified", 0))
        return data

    def get_user(self, username: str) -> dict | None:
        normalized = username.strip().casefold()
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM users WHERE username=?", (normalized,)
            ).fetchone()
        return self._hydrate_user_row(row)

    def get_user_by_oauth(self, issuer: str, sub: str) -> dict | None:
        normalized_issuer = issuer.strip()
        normalized_sub = sub.strip()
        if not normalized_issuer or not normalized_sub:
            return None
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM users WHERE oauth_issuer=? AND oauth_sub=?",
                (normalized_issuer, normalized_sub),
            ).fetchone()
        return self._hydrate_user_row(row)

    def create_user(
        self,
        username: str,
        password_salt: str,
        password_hash: str,
        kdf_params: dict,
        *,
        auth_provider: str = "local",
        oauth_issuer: str = "",
        oauth_sub: str = "",
        email: str = "",
        email_verified: bool = False,
        display_name: str = "",
    ) -> dict:
        normalized = username.strip().casefold()
        created_at = self._local_iso_timestamp()
        with self.connect() as db:
            db.execute(
                """INSERT INTO users(
                    username, password_salt, password_hash, kdf_params, created_at,
                    auth_provider, oauth_issuer, oauth_sub, email, email_verified, display_name
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    normalized,
                    password_salt,
                    password_hash,
                    json.dumps(kdf_params),
                    created_at,
                    auth_provider,
                    oauth_issuer.strip(),
                    oauth_sub.strip(),
                    email.strip().casefold(),
                    1 if email_verified else 0,
                    display_name.strip(),
                ),
            )
        return self.get_user(normalized)

    def bind_oauth_identity(
        self,
        username: str,
        *,
        auth_provider: str,
        oauth_issuer: str,
        oauth_sub: str,
        email: str,
        email_verified: bool,
        display_name: str = "",
    ) -> dict | None:
        normalized = username.strip().casefold()
        with self.connect() as db:
            db.execute(
                """UPDATE users
                SET auth_provider=?, oauth_issuer=?, oauth_sub=?,
                    email=?, email_verified=?, display_name=?
                WHERE username=?""",
                (
                    auth_provider,
                    oauth_issuer.strip(),
                    oauth_sub.strip(),
                    email.strip().casefold(),
                    1 if email_verified else 0,
                    display_name.strip(),
                    normalized,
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
        granted_at = self._local_iso_timestamp()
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

    def record_failed_login(
        self, username: str, source_key: str = "local", *, now: int | None = None
    ) -> None:
        normalized = username.strip().casefold()
        resolved_source = self._normalize_source_key(source_key)
        ts = int(time.time()) if now is None else int(now)
        with self.connect() as db:
            db.execute(
                "INSERT INTO login_attempts(username, source_key, attempted_at) VALUES (?,?,?)",
                (normalized, resolved_source, ts),
            )

    def clear_failed_logins(self, username: str, source_key: str = "local") -> None:
        normalized = username.strip().casefold()
        resolved_source = self._normalize_source_key(source_key)
        with self.connect() as db:
            db.execute(
                "DELETE FROM login_attempts WHERE username=? AND source_key=?",
                (normalized, resolved_source),
            )

    def count_recent_failed_logins(
        self,
        username: str,
        source_key: str = "local",
        *,
        window_seconds: int = 300,
        now: int | None = None,
    ) -> int:
        normalized = username.strip().casefold()
        resolved_source = self._normalize_source_key(source_key)
        ts = int(time.time()) if now is None else int(now)
        cutoff = ts - max(1, int(window_seconds))
        with self.connect() as db:
            db.execute(
                "DELETE FROM login_attempts WHERE attempted_at <= ?",
                (cutoff,),
            )
            row = db.execute(
                """SELECT COUNT(*) FROM login_attempts
                WHERE username=? AND source_key=? AND attempted_at > ?""",
                (normalized, resolved_source, cutoff),
            ).fetchone()
        return int(row[0]) if row else 0

    def login_lockout_remaining(
        self,
        username: str,
        source_key: str = "local",
        *,
        max_attempts: int = 5,
        window_seconds: int = 300,
        now: int | None = None,
    ) -> int:
        normalized = username.strip().casefold()
        resolved_source = self._normalize_source_key(source_key)
        ts = int(time.time()) if now is None else int(now)
        window = max(1, int(window_seconds))
        cutoff = ts - window
        with self.connect() as db:
            db.execute(
                "DELETE FROM login_attempts WHERE attempted_at <= ?",
                (cutoff,),
            )
            rows = db.execute(
                """SELECT attempted_at FROM login_attempts
                WHERE username=? AND source_key=? AND attempted_at > ?
                ORDER BY attempted_at DESC""",
                (normalized, resolved_source, cutoff),
            ).fetchall()
        if len(rows) < max(1, int(max_attempts)):
            return 0
        oldest_blocking = int(rows[max_attempts - 1][0])
        return max(1, oldest_blocking + window - ts)
