"""SQLite database connection, schema versioning, and corruption recovery."""

from __future__ import annotations

import logging
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import config

logger = logging.getLogger("the_loop.database")


class DatabaseError(Exception):
    """Raised when a database file is damaged or incompatible."""


class Database:
    """Manages SQLite connections, schema initialization, and atomic transactions."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else config.DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.corrupt_backup_path: Path | None = None

    def connect(self) -> sqlite3.Connection:
        """Open a SQLite connection with foreign keys and row factory enabled."""
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def session(self, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        """Yield a SQLite connection that commits/rolls back and always closes on exit."""
        conn = self.connect()
        try:
            if immediate:
                conn.execute("BEGIN IMMEDIATE;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> bool:
        """Initialize or validate schema. Returns True if healthy, False if recovered from corruption."""
        try:
            with self.session() as conn:
                integrity = conn.execute("PRAGMA quick_check;").fetchone()
                if not integrity or integrity[0] != "ok":
                    raise sqlite3.DatabaseError(f"Integrity check failed: {integrity}")
                self._ensure_schema(conn)
            return True
        except (sqlite3.DatabaseError, DatabaseError) as exc:
            logger.error("Damaged database detected at %s: %s", self.db_path, exc)
            self.corrupt_backup_path = self.backup_corrupt_db()
            with self.session() as conn:
                self._ensure_schema(conn)
            return False

    def backup_corrupt_db(self) -> Path | None:
        """Preserve a damaged database as a timestamped backup and remove the broken primary."""
        if not self.db_path.exists():
            return None
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_path = self.db_path.with_name(f"{self.db_path.name}.corrupt.{stamp}.bak")
        shutil.copy2(self.db_path, backup_path)
        self.db_path.unlink(missing_ok=True)
        logger.warning("Backed up damaged save database to %s", backup_path)
        return backup_path

    def _ensure_schema(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        row = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version';"
        ).fetchone()
        if row is not None:
            found_version = int(row["value"])
            if found_version > config.SCHEMA_VERSION:
                raise DatabaseError(
                    f"Unsupported newer schema version {found_version} (max {config.SCHEMA_VERSION})."
                )
        else:
            conn.execute(
                "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('schema_version', ?);",
                (str(config.SCHEMA_VERSION),),
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS save_games (
                save_id INTEGER PRIMARY KEY,
                save_name TEXT NOT NULL,
                chapter_id TEXT NOT NULL,
                loop_number INTEGER NOT NULL,
                player_x REAL NOT NULL,
                player_y REAL NOT NULL,
                player_angle REAL NOT NULL,
                inventory_json TEXT NOT NULL DEFAULT '[]',
                progress_flags_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                save_id INTEGER NOT NULL,
                object_id TEXT NOT NULL,
                room_id TEXT NOT NULL,
                serialized_state TEXT NOT NULL,
                PRIMARY KEY (save_id, object_id),
                FOREIGN KEY (save_id) REFERENCES save_games(save_id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS clues (
                save_id INTEGER NOT NULL,
                clue_id TEXT NOT NULL,
                discovered INTEGER NOT NULL,
                discovered_at TEXT NOT NULL,
                PRIMARY KEY (save_id, clue_id),
                FOREIGN KEY (save_id) REFERENCES save_games(save_id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS puzzle_progress (
                save_id INTEGER NOT NULL,
                puzzle_id TEXT NOT NULL,
                status TEXT NOT NULL,
                completion_loop INTEGER,
                PRIMARY KEY (save_id, puzzle_id),
                FOREIGN KEY (save_id) REFERENCES save_games(save_id) ON DELETE CASCADE
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ghost_recordings (
                save_id INTEGER NOT NULL,
                recording_id TEXT NOT NULL,
                chapter_id TEXT NOT NULL,
                loop_number INTEGER NOT NULL,
                recording_json TEXT NOT NULL,
                duration REAL NOT NULL,
                PRIMARY KEY (save_id, recording_id),
                FOREIGN KEY (save_id) REFERENCES save_games(save_id) ON DELETE CASCADE
            );
            """
        )
