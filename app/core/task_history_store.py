"""Privacy-minimal, bounded persistence for delegated task lifecycle metadata.

Task text, prompts, provider output, credentials, and conversation content are
never accepted by this store. Only opaque task/batch IDs, profile IDs, status and timestamps
are persisted. Call recover_incomplete() once during application startup.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path


STATUSES = frozenset({
    "requesting_approval", "awaiting_approval", "running",
    "completed", "failed", "denied", "cancelled", "interrupted", "resubmitted", "revoked",
})
ACTIVE_STATUSES = ("requesting_approval", "awaiting_approval", "running")


@dataclass(frozen=True)
class TaskHistoryRecord:
    task_id: str
    sender_profile: str
    recipient_profile: str
    status: str
    created_at: float
    updated_at: float
    batch_id: str | None = None


class _ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()


class TaskHistoryStore:
    """SQLite metadata store that never prunes on writes; cleanup is user-initiated.

    max_records now limits query page sizes only. It is not a persistence cap.
    """

    def __init__(self, path: str | Path | None = None, *, max_records: int = 500) -> None:
        if type(max_records) is not int or not 1 <= max_records <= 10000:
            raise ValueError("max_records must be an integer between 1 and 10000")
        if path is None:
            from core.paths import data
            path = data("memory", "task_history.sqlite3")
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.max_records = max_records
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS task_history (
                    task_id TEXT PRIMARY KEY,
                    sender_profile TEXT NOT NULL,
                    recipient_profile TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    batch_id TEXT
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(task_history)")}
            if "batch_id" not in columns:
                db.execute("ALTER TABLE task_history ADD COLUMN batch_id TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_task_history_updated ON task_history(updated_at)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_task_history_created ON task_history(created_at, task_id)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_task_history_batch ON task_history(batch_id)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS task_result_shares (
                    share_id TEXT PRIMARY KEY,
                    source_task_id TEXT NOT NULL,
                    share_task_id TEXT NOT NULL,
                    sender_profile TEXT NOT NULL,
                    recipient_profile TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_task_result_shares_sender ON task_result_shares(sender_profile, updated_at)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_task_result_shares_created ON task_result_shares(sender_profile, created_at, share_id)")
        self.recover_incomplete()

    def _connect(self):
        db = sqlite3.connect(str(self.path), timeout=5.0, factory=_ClosingConnection)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=5000")
        return db

    @staticmethod
    def _text(value: str, label: str) -> str:
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 128:
            raise ValueError(f"{label} must contain 1–128 characters")
        return value.strip()

    @staticmethod
    def _status(value: str) -> str:
        if not isinstance(value, str) or value not in STATUSES:
            raise ValueError("Unsupported task status")
        return value

    def record(self, task_id: str, sender_profile: str,
               recipient_profile: str, status: str, *, batch_id: str | None = None) -> None:
        task_id = self._text(task_id, "task_id")
        sender_profile = self._text(sender_profile, "sender_profile")
        recipient_profile = self._text(recipient_profile, "recipient_profile")
        status = self._status(status)
        if batch_id is not None:
            batch_id = self._text(batch_id, "batch_id")
        now = time.time()
        with self._connect() as db:
            db.execute("""
                INSERT INTO task_history
                    (task_id, sender_profile, recipient_profile, status, created_at, updated_at, batch_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    sender_profile=excluded.sender_profile,
                    recipient_profile=excluded.recipient_profile,
                    status=excluded.status,
                    updated_at=excluded.updated_at,
                    batch_id=COALESCE(excluded.batch_id, task_history.batch_id)
            """, (task_id, sender_profile, recipient_profile, status, now, now, batch_id))

    def record_result_share(self, share_id: str, source_task_id: str, share_task_id: str,
                            sender_profile: str, recipient_profile: str, status: str) -> None:
        """Store share audit metadata only; result content is never accepted."""
        share_id = self._text(share_id, "share_id")
        source_task_id = self._text(source_task_id, "source_task_id")
        share_task_id = self._text(share_task_id, "share_task_id")
        sender_profile = self._text(sender_profile, "sender_profile")
        recipient_profile = self._text(recipient_profile, "recipient_profile")
        status = self._status(status)
        now = time.time()
        with self._connect() as db:
            db.execute("""
                INSERT INTO task_result_shares
                    (share_id, source_task_id, share_task_id, sender_profile,
                     recipient_profile, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (share_id, source_task_id, share_task_id, sender_profile,
                  recipient_profile, status, now, now))

    def update_result_share_status(self, share_id: str, status: str) -> bool:
        share_id = self._text(share_id, "share_id")
        status = self._status(status)
        with self._connect() as db:
            cur = db.execute(
                "UPDATE task_result_shares SET status=?, updated_at=? WHERE share_id=?",
                (status, time.time(), share_id),
            )
            return cur.rowcount == 1

    def count_result_shares(self, *, sender_profile: str) -> int:
        sender_profile = self._text(sender_profile, "sender_profile")
        with self._connect() as db:
            row = db.execute(
                "SELECT COUNT(*) FROM task_result_shares WHERE sender_profile=?",
                (sender_profile,),
            ).fetchone()
        return int(row[0])

    def list_result_shares(
        self, *, sender_profile: str, limit: int | None = None, offset: int = 0,
    ) -> tuple[dict, ...]:
        sender_profile = self._text(sender_profile, "sender_profile")
        if limit is None:
            limit = min(100, self.max_records)
        if type(limit) is not int or not 1 <= limit <= self.max_records:
            raise ValueError(f"limit must be between 1 and {self.max_records}")
        if type(offset) is not int or not 0 <= offset <= 2_147_483_647:
            raise ValueError("offset must be a non-negative integer")
        with self._connect() as db:
            rows = db.execute("""
                SELECT share_id, source_task_id, share_task_id, sender_profile,
                       recipient_profile, status, created_at, updated_at
                FROM task_result_shares WHERE sender_profile=?
                ORDER BY created_at DESC, share_id ASC LIMIT ? OFFSET ?
            """, (sender_profile, limit, offset)).fetchall()
        return tuple(dict(row) for row in rows)

    def iter_result_shares(self, *, sender_profile: str, batch_size: int = 500):
        """Stream every share-audit row for one sender from a stable SQLite snapshot."""
        sender_profile = self._text(sender_profile, "sender_profile")
        if type(batch_size) is not int or not 1 <= batch_size <= 5000:
            raise ValueError("batch_size must be between 1 and 5000")
        db = self._connect()
        cursor = None
        try:
            cursor = db.execute(
                """SELECT share_id, source_task_id, share_task_id, sender_profile,
                          recipient_profile, status, created_at, updated_at
                   FROM task_result_shares WHERE sender_profile=?
                   ORDER BY created_at DESC, share_id ASC""",
                (sender_profile,),
            )
            while True:
                batch = cursor.fetchmany(batch_size)
                if not batch:
                    break
                for row in batch:
                    yield dict(row)
        finally:
            if cursor is not None:
                cursor.close()
            db.close()

    def set_status(self, task_id: str, status: str) -> bool:
        task_id = self._text(task_id, "task_id")
        status = self._status(status)
        with self._connect() as db:
            cur = db.execute(
                "UPDATE task_history SET status=?, updated_at=? WHERE task_id=?",
                (status, time.time(), task_id),
            )
            return cur.rowcount == 1

    def recover_incomplete(self) -> int:
        marks = ",".join("?" for _ in ACTIVE_STATUSES)
        with self._connect() as db:
            now = time.time()
            cur = db.execute(
                f"UPDATE task_history SET status='interrupted', updated_at=? WHERE status IN ({marks})",
                (now, *ACTIVE_STATUSES),
            )
            db.execute(
                f"UPDATE task_result_shares SET status='interrupted', updated_at=? WHERE status IN ({marks})",
                (now, *ACTIVE_STATUSES),
            )
            return cur.rowcount

    def get_record(self, task_id: str) -> TaskHistoryRecord | None:
        task_id = self._text(task_id, "task_id")
        with self._connect() as db:
            row = db.execute(
                """SELECT task_id, sender_profile, recipient_profile, status, created_at, updated_at, batch_id
                   FROM task_history WHERE task_id=?""", (task_id,)
            ).fetchone()
        return TaskHistoryRecord(**dict(row)) if row is not None else None

    def _record_filter_sql(self, *, sender_profile: str | None = None,
                           status: str | None = None, query: str | None = None):
        clauses = []
        params: list[object] = []
        if sender_profile is not None:
            clauses.append("sender_profile = ?")
            params.append(self._text(sender_profile, "sender_profile"))
        if status is not None and status != "all":
            clauses.append("status = ?")
            params.append(self._status(status))
        if query is not None and query.strip():
            needle = f"%{query.strip()}%"
            clauses.append("(task_id LIKE ? OR recipient_profile LIKE ? OR status LIKE ? OR batch_id LIKE ?)")
            params.extend((needle, needle, needle, needle))
        return ((" WHERE " + " AND ".join(clauses)) if clauses else ""), params

    def count_records(self, *, sender_profile: str | None = None,
                      status: str | None = None, query: str | None = None) -> int:
        """Count every matching persisted metadata row, not just the visible page."""
        where, params = self._record_filter_sql(
            sender_profile=sender_profile, status=status, query=query,
        )
        with self._connect() as db:
            row = db.execute("SELECT COUNT(*) FROM task_history" + where, params).fetchone()
        return int(row[0])

    def list_records(
        self, *, limit: int | None = None, offset: int = 0,
        sender_profile: str | None = None, status: str | None = None,
        query: str | None = None,
    ) -> tuple[TaskHistoryRecord, ...]:
        """Return one bounded page of metadata, optionally scoped and filtered."""
        if limit is None:
            limit = min(100, self.max_records)
        if type(limit) is not int or not 1 <= limit <= self.max_records:
            raise ValueError(f"limit must be between 1 and {self.max_records}")
        if type(offset) is not int or not 0 <= offset <= 2_147_483_647:
            raise ValueError("offset must be a non-negative integer")
        where, params = self._record_filter_sql(
            sender_profile=sender_profile, status=status, query=query,
        )
        params.extend((limit, offset))
        with self._connect() as db:
            rows = db.execute(
                """SELECT task_id, sender_profile, recipient_profile, status, created_at, updated_at, batch_id
                   FROM task_history""" + where + " ORDER BY created_at DESC, task_id ASC LIMIT ? OFFSET ?", params
            ).fetchall()
        return tuple(TaskHistoryRecord(**dict(row)) for row in rows)

    def iter_records(
        self, *, sender_profile: str | None = None, status: str | None = None,
        query: str | None = None, batch_size: int = 500,
    ):
        """Stream every matching metadata record from one stable SQLite read snapshot."""
        if type(batch_size) is not int or not 1 <= batch_size <= 5000:
            raise ValueError("batch_size must be between 1 and 5000")
        where, params = self._record_filter_sql(
            sender_profile=sender_profile, status=status, query=query,
        )
        db = self._connect()
        cursor = None
        try:
            cursor = db.execute(
                """SELECT task_id, sender_profile, recipient_profile, status,
                          created_at, updated_at, batch_id
                   FROM task_history""" + where
                + " ORDER BY created_at DESC, task_id ASC",
                params,
            )
            while True:
                batch = cursor.fetchmany(batch_size)
                if not batch:
                    break
                for row in batch:
                    yield TaskHistoryRecord(**dict(row))
        finally:
            if cursor is not None:
                cursor.close()
            db.close()

    def delete_for_profile(self, task_id: str, sender_profile: str) -> bool:
        """Delete one terminal metadata record owned by the given sender."""
        task_id = self._text(task_id, "task_id")
        sender_profile = self._text(sender_profile, "sender_profile")
        marks = ",".join("?" for _ in ACTIVE_STATUSES)
        with self._connect() as db:
            cur = db.execute(
                f"DELETE FROM task_history WHERE task_id=? AND sender_profile=? "
                f"AND status NOT IN ({marks})",
                (task_id, sender_profile, *ACTIVE_STATUSES),
            )
            if cur.rowcount == 1:
                db.execute(
                    f"DELETE FROM task_result_shares WHERE sender_profile=? "
                    f"AND (source_task_id=? OR share_task_id=?) AND status NOT IN ({marks})",
                    (sender_profile, task_id, task_id, *ACTIVE_STATUSES),
                )
            return cur.rowcount == 1

    def profile_inventory(self, profile_id: str) -> dict:
        """Count task/share metadata and active work involving a profile as sender or recipient."""
        profile_id = self._text(profile_id, "profile_id")
        with self._connect() as db:
            tasks = db.execute(
                f"""SELECT status, COUNT(*) AS count FROM task_history
                    WHERE sender_profile=? OR recipient_profile=?
                    GROUP BY status""",
                (profile_id, profile_id),
            ).fetchall()
            shares = db.execute(
                f"""SELECT status, COUNT(*) AS count FROM task_result_shares
                    WHERE sender_profile=? OR recipient_profile=?
                    GROUP BY status""",
                (profile_id, profile_id),
            ).fetchall()
        task_counts = {row["status"]: row["count"] for row in tasks}
        share_counts = {row["status"]: row["count"] for row in shares}
        active_tasks = sum(task_counts.get(status, 0) for status in ACTIVE_STATUSES)
        active_shares = sum(share_counts.get(status, 0) for status in ACTIVE_STATUSES)
        return {
            "profile_id": profile_id,
            "task_record_count": sum(task_counts.values()),
            "active_task_count": active_tasks,
            "task_status_counts": task_counts,
            "result_share_count": sum(share_counts.values()),
            "active_result_share_count": active_shares,
            "result_share_status_counts": share_counts,
        }

    def export_profile_metadata(self, profile_id: str) -> str:
        """Export only opaque metadata for every task/share involving a profile."""
        profile_id = self._text(profile_id, "profile_id")
        with self._connect() as db:
            tasks = db.execute(
                """SELECT task_id, sender_profile, recipient_profile, status,
                          created_at, updated_at, batch_id
                   FROM task_history
                   WHERE sender_profile=? OR recipient_profile=?
                   ORDER BY updated_at DESC""",
                (profile_id, profile_id),
            ).fetchall()
            shares = db.execute(
                """SELECT share_id, source_task_id, share_task_id, sender_profile,
                          recipient_profile, status, created_at, updated_at
                   FROM task_result_shares
                   WHERE sender_profile=? OR recipient_profile=?
                   ORDER BY updated_at DESC""",
                (profile_id, profile_id),
            ).fetchall()
        import json
        from datetime import datetime, timezone
        return json.dumps({
            "schema": "batman.profile-task-metadata.v1",
            "profile_id": profile_id,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "tasks": [dict(row) for row in tasks],
            "result_shares": [dict(row) for row in shares],
        }, ensure_ascii=False, indent=2) + "\n"

    def prune(self, *, retention_days: int = 30) -> int:
        if type(retention_days) is not int or not 1 <= retention_days <= 3650:
            raise ValueError("retention_days must be an integer between 1 and 3650")
        cutoff = time.time() - retention_days * 86400
        with self._connect() as db:
            cur = db.execute(
                "DELETE FROM task_history WHERE updated_at < ? AND status NOT IN (?, ?, ?)",
                (cutoff, *ACTIVE_STATUSES),
            )
            shares = db.execute(
                "DELETE FROM task_result_shares WHERE updated_at < ? AND status NOT IN (?, ?, ?)",
                (cutoff, *ACTIVE_STATUSES),
            )
            return cur.rowcount + shares.rowcount

    def delete(self, task_id: str) -> bool:
        task_id = self._text(task_id, "task_id")
        with self._connect() as db:
            cur = db.execute("DELETE FROM task_history WHERE task_id=?", (task_id,))
            if cur.rowcount == 1:
                db.execute(
                    "DELETE FROM task_result_shares WHERE (source_task_id=? OR share_task_id=?) "
                    "AND status NOT IN (?, ?, ?)",
                    (task_id, task_id, *ACTIVE_STATUSES),
                )
            return cur.rowcount == 1

    def clear(self) -> int:
        with self._connect() as db:
            cur = db.execute("DELETE FROM task_history")
            shares = db.execute("DELETE FROM task_result_shares")
            return cur.rowcount + shares.rowcount


    def prune_for_profile(self, sender_profile: str, *, retention_days: int = 30) -> int:
        """Prune old terminal records belonging only to one sender profile."""
        sender_profile = self._text(sender_profile, "sender_profile")
        if type(retention_days) is not int or not 1 <= retention_days <= 3650:
            raise ValueError("retention_days must be an integer between 1 and 3650")
        cutoff = time.time() - retention_days * 86400
        with self._connect() as db:
            cur = db.execute(
                "DELETE FROM task_history WHERE sender_profile=? AND updated_at < ? "
                "AND status NOT IN (?, ?, ?)",
                (sender_profile, cutoff, *ACTIVE_STATUSES),
            )
            shares = db.execute(
                "DELETE FROM task_result_shares WHERE sender_profile=? AND updated_at < ? "
                "AND status NOT IN (?, ?, ?)",
                (sender_profile, cutoff, *ACTIVE_STATUSES),
            )
            return cur.rowcount + shares.rowcount

    def clear_for_profile(self, sender_profile: str) -> int:
        """Clear terminal records for one sender; active tasks remain intact."""
        sender_profile = self._text(sender_profile, "sender_profile")
        marks = ",".join("?" for _ in ACTIVE_STATUSES)
        with self._connect() as db:
            cur = db.execute(
                f"DELETE FROM task_history WHERE sender_profile=? AND status NOT IN ({marks})",
                (sender_profile, *ACTIVE_STATUSES),
            )
            shares = db.execute(
                f"DELETE FROM task_result_shares WHERE sender_profile=? AND status NOT IN ({marks})",
                (sender_profile, *ACTIVE_STATUSES),
            )
            return cur.rowcount + shares.rowcount
