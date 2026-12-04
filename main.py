
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Optional

from policy_engine import evaluate_action
from approvals import (
    create_approval,
    get_approval,
    get_pending_approvals,
    decide_approval,
    execute_approved_action,
)
from database import (
    initialize_database,
    save_audit,
    get_all_audit,
)


app = FastAPI(
    title="GRACIE",
    description="General-purpose Reasoning, Autonomous Coordination and Intelligence Engine",
    version="1.0.0",
)

initialize_database()


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str
    amount: Optional[float] = None
    params: dict = Field(default_factory=dict)


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool


@app.get("/")
def home():
    return {
        "assistant": "GRACIE",
        "status": "online",
        "version": "1.0.0",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/evaluate")
def evaluate(request: ActionRequest):
    normalized_action = (
        request.action.strip().lower()
        if isinstance(request.action, str)
        else ""
    )

    result = evaluate_action(
        normalized_action,
        request.amount
    )

    result["params"] = request.params

    if result["decision"] == "REQUIRE_APPROVAL":
        approval = create_approval(
            action=normalized_action,
            amount=request.amount,
            params=request.params,
        )
        result["approval"] = approval

    save_audit(result)
    return result


@app.get("/approvals")
def approvals():
    return get_pending_approvals()


@app.get("/approvals/{approval_id}")
def approval_detail(approval_id: str):
    result = get_approval(approval_id)

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found."
        )

    return result


@app.post("/approvals/{approval_id}/decision")
def approval_decision(
    approval_id: str,
    request: ApprovalDecision
):
    result, status = decide_approval(
        approval_id,
        request.approved
    )

    if status == "NOT_FOUND":
        raise HTTPException(
            status_code=404,
            detail="Approval request not found."
        )

    if status == "CONFLICT":
        raise HTTPException(
            status_code=409,
            detail="Approval request has already been decided."
        )

    audit_entry = {
        "assistant": "GRACIE",
        "action": result["action"],
        "decision": result["status"],
        "approval": result,
        "event": "HUMAN_APPROVAL_DECISION",
    }

    save_audit(audit_entry)
    return result


@app.post("/approvals/{approval_id}/execute")
def execute_approval(approval_id: str):
    result, status = execute_approved_action(approval_id)

    if status == "NOT_FOUND":
        raise HTTPException(
            status_code=404,
            detail="Approval request not found."
        )

    if status == "CONFLICT":
        raise HTTPException(
            status_code=409,
            detail="Only an approved, not-yet-executed request can be executed."
        )

    result["execution_note"] = (
        "Demo simulation only. No external action was performed."
    )

    save_audit({
        "assistant": "GRACIE",
        "action": result["action"],
        "decision": "EXECUTED",
        "approval": result,
        "event": "SIMULATED_EXECUTION",
    })

    return result


@app.get("/audit")
def audit():
    return get_all_audit()
