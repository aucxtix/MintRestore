"""SQLite metadata store for backup snapshots, restore runs, and history."""

from dataclasses import dataclass
from pathlib import Path
import sqlite3


@dataclass
class BackupRecord:
    """Summary row stored in SQLite for a backup snapshot."""

    id: int
    version_tag: str
    created_at: str
    distro: str
    desktop_env: str
    total_files: int
    total_bytes: int
    manifest_path: str
    status: str


class MetadataStore:
    """Lightweight SQLite store for MintRestore local history."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS backups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version_tag TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    distro TEXT NOT NULL,
                    desktop_env TEXT NOT NULL,
                    total_files INTEGER NOT NULL,
                    total_bytes INTEGER NOT NULL,
                    manifest_path TEXT NOT NULL,
                    status TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS restores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version_tag TEXT NOT NULL,
                    restored_at TEXT NOT NULL,
                    dry_run INTEGER NOT NULL,
                    restored_count INTEGER NOT NULL,
                    skipped_count INTEGER NOT NULL,
                    rollback_path TEXT,
                    status TEXT NOT NULL
                );
                """
            )

    def record_backup(
        self,
        version_tag: str,
        created_at: str,
        distro: str,
        desktop_env: str,
        total_files: int,
        total_bytes: int,
        manifest_path: str,
        status: str = "completed",
    ) -> int:
        """Insert a backup record and return its row id."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO backups (
                    version_tag, created_at, distro, desktop_env,
                    total_files, total_bytes, manifest_path, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_tag,
                    created_at,
                    distro,
                    desktop_env,
                    total_files,
                    total_bytes,
                    manifest_path,
                    status,
                ),
            )
            return int(cur.lastrowid)

    def list_backups(self, limit: int = 20) -> list[BackupRecord]:
        """Return recent backup records newest-first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM backups ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [BackupRecord(**dict(r)) for r in rows]

    def record_restore(
        self,
        version_tag: str,
        restored_at: str,
        dry_run: bool,
        restored_count: int,
        skipped_count: int,
        rollback_path: str | None,
        status: str = "completed",
    ) -> int:
        """Insert a restore run record."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO restores (
                    version_tag, restored_at, dry_run, restored_count,
                    skipped_count, rollback_path, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_tag,
                    restored_at,
                    int(dry_run),
                    restored_count,
                    skipped_count,
                    rollback_path,
                    status,
                ),
            )
            return int(cur.lastrowid)
