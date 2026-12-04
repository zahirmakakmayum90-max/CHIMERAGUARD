import json
import sqlite3

DB_NAME = "gracie.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                amount REAL,
                params_json TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL,
                execution_state TEXT NOT NULL DEFAULT 'NOT_EXECUTED',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                decided_at TIMESTAMP,
                executed_at TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                assistant TEXT NOT NULL,
                action TEXT,
                decision TEXT,
                approval_id TEXT,
                status TEXT,
                details_json TEXT NOT NULL DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(audit_logs)").fetchall()
        }
        if "details_json" not in columns:
            conn.execute("""
                ALTER TABLE audit_logs
                ADD COLUMN details_json TEXT NOT NULL DEFAULT '{}'
            """)


def create_approval_record(approval_id, action, amount=None, params=None):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO approvals
            (approval_id, action, amount, params_json, status, execution_state)
            VALUES (?, ?, ?, ?, 'PENDING', 'NOT_EXECUTED')
        """, (
            approval_id,
            action,
            amount,
            json.dumps(params or {}, default=str)
        ))


def get_approval_record(approval_id):
    with get_connection() as conn:
        row = conn.execute("""
            SELECT * FROM approvals WHERE approval_id = ?
        """, (approval_id,)).fetchone()
    return dict(row) if row else None


def get_pending_approval_records():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM approvals
            WHERE status = 'PENDING'
            ORDER BY created_at DESC
        """).fetchall()
    return [dict(row) for row in rows]


def update_approval_record(approval_id, status):
    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE approvals
            SET status = ?, decided_at = CURRENT_TIMESTAMP
            WHERE approval_id = ? AND status = 'PENDING'
        """, (status, approval_id))
        return cursor.rowcount == 1


def mark_approval_executed(approval_id):
    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE approvals
            SET execution_state = 'EXECUTED',
                executed_at = CURRENT_TIMESTAMP
            WHERE approval_id = ?
              AND status = 'APPROVED'
              AND execution_state = 'NOT_EXECUTED'
        """, (approval_id,))
        return cursor.rowcount == 1


def save_audit(entry):
    approval = entry.get("approval") or {}
    decision = entry.get("decision")
    if isinstance(decision, (dict, list)):
        decision = json.dumps(decision, default=str)

    details = {
        k: v for k, v in entry.items()
        if k not in {"assistant", "action", "decision", "approval"}
    }

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO audit_logs
            (assistant, action, decision, approval_id, status, details_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            entry.get("assistant", "GRACIE"),
            entry.get("action"),
            decision,
            approval.get("approval_id") or entry.get("approval_id"),
            approval.get("status") or entry.get("status"),
            json.dumps(details, default=str)
        ))


def get_all_audit():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]