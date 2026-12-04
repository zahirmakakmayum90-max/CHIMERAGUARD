
import uuid

from database import (
    create_approval_record,
    get_approval_record,
    update_approval_record,
    mark_approval_executed,
)


def create_approval(action: str, amount=None, params=None) -> dict:
    approval_id = str(uuid.uuid4())

    create_approval_record(
        approval_id=approval_id,
        action=action,
        amount=amount,
        params=params or {}
    )

    return get_approval(approval_id)


def get_approval(approval_id: str):
    record = get_approval_record(approval_id)

    if not record:
        return None

    return {
        "approval_id": record["approval_id"],
        "action": record["action"],
        "amount": record["amount"],
        "status": record["status"],
        "execution_state": record["execution_state"],
        "created_at": record["created_at"],
    }


def get_pending_approvals() -> list:
    from database import get_connection

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT approval_id FROM approvals
            WHERE status = 'PENDING'
            ORDER BY created_at DESC
        """).fetchall()

    return [
        get_approval(row["approval_id"])
        for row in rows
    ]


def decide_approval(approval_id: str, approved: bool):
    record = get_approval(approval_id)

    if not record:
        return None, "NOT_FOUND"

    if record["status"] != "PENDING":
        return record, "CONFLICT"

    new_status = "APPROVED" if approved else "REJECTED"

    updated = update_approval_record(approval_id, new_status)

    if not updated:
        return get_approval(approval_id), "CONFLICT"

    return get_approval(approval_id), "OK"


def execute_approved_action(approval_id: str):
    record = get_approval(approval_id)

    if not record:
        return None, "NOT_FOUND"

    if record["status"] != "APPROVED":
        return record, "CONFLICT"

    if record["execution_state"] == "EXECUTED":
        return record, "CONFLICT"

    updated = mark_approval_executed(approval_id)

    if not updated:
        return get_approval(approval_id), "CONFLICT"

    return get_approval(approval_id), "OK"
