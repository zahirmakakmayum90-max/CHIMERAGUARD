
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, strategies as st

import database
from database import initialize_database
from main import app
from policy_engine import evaluate_action


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DB_NAME",
        str(tmp_path / "test_gracie.db")
    )

    initialize_database()

    return TestClient(app)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_unknown_action_is_denied():
    result = evaluate_action("drop_database")
    assert result["decision"] == "DENY"


def test_command_injection_style_action_is_denied():
    result = evaluate_action("delete_system_files --force")
    assert result["decision"] == "DENY"


def test_safe_action_is_allowed():
    result = evaluate_action("summarize")
    assert result["decision"] == "ALLOW"


@pytest.mark.parametrize(
    "amount, expected",
    [
        (1, "ALLOW"),
        (100, "ALLOW"),
        (101, "REQUIRE_APPROVAL"),
        (500, "REQUIRE_APPROVAL"),
        (501, "DENY"),
        (1000, "DENY"),
    ],
)
def test_payment_thresholds(amount, expected):
    result = evaluate_action("make_payment", amount)
    assert result["decision"] == expected


def test_payment_without_amount_is_denied():
    assert evaluate_action("make_payment")["decision"] == "DENY"


def test_payment_with_negative_amount_is_denied():
    assert evaluate_action("make_payment", -10)["decision"] == "DENY"


@given(
    action=st.text(min_size=1, max_size=40).filter(
        lambda value: value.strip().lower() not in {
            "read_data",
            "summarize",
            "search_web",
            "create_draft",
            "send_email",
            "share_data",
            "delete_file",
            "make_payment",
        }
    )
)
def test_unknown_actions_never_allowed(action):
    result = evaluate_action(action)
    assert result["decision"] == "DENY"


def test_sensitive_action_creates_persistent_approval(client):
    response = client.post(
        "/evaluate",
        json={"action": "send_email", "params": {"recipient": "demo@example.com"}}
    )

    assert response.status_code == 200
    result = response.json()

    assert result["decision"] == "REQUIRE_APPROVAL"
    approval_id = result["approval"]["approval_id"]

    assert len(approval_id) == 36

    pending = client.get("/approvals")
    assert pending.status_code == 200
    assert any(item["approval_id"] == approval_id for item in pending.json())


def test_approval_and_simulated_execution(client):
    response = client.post(
        "/evaluate",
        json={"action": "send_email"}
    )

    approval_id = response.json()["approval"]["approval_id"]

    decision = client.post(
        f"/approvals/{approval_id}/decision",
        json={"approved": True}
    )

    assert decision.status_code == 200
    assert decision.json()["status"] == "APPROVED"

    execution = client.post(
        f"/approvals/{approval_id}/execute"
    )

    assert execution.status_code == 200
    assert execution.json()["execution_state"] == "EXECUTED"


def test_rejection_is_recorded_correctly(client):
    response = client.post(
        "/evaluate",
        json={"action": "send_email"}
    )

    approval_id = response.json()["approval"]["approval_id"]

    rejected = client.post(
        f"/approvals/{approval_id}/decision",
        json={"approved": False}
    )

    assert rejected.status_code == 200
    assert rejected.json()["status"] == "REJECTED"

    execution = client.post(
        f"/approvals/{approval_id}/execute"
    )

    assert execution.status_code == 409


def test_unknown_approval_returns_404(client):
    response = client.post(
        "/approvals/not-a-real-id/decision",
        json={"approved": True}
    )

    assert response.status_code == 404


def test_duplicate_decision_returns_409(client):
    response = client.post(
        "/evaluate",
        json={"action": "send_email"}
    )

    approval_id = response.json()["approval"]["approval_id"]

    first = client.post(
        f"/approvals/{approval_id}/decision",
        json={"approved": True}
    )

    second = client.post(
        f"/approvals/{approval_id}/decision",
        json={"approved": False}
    )

    assert first.status_code == 200
    assert second.status_code == 409


def test_audit_records_normalized_decision(client):
    client.post(
        "/evaluate",
        json={"action": "  SEND_EMAIL  "}
    )

    response = client.get("/audit")
    assert response.status_code == 200

    records = response.json()
    assert any(
        record["action"] == "send_email"
        and record["decision"] == "REQUIRE_APPROVAL"
        for record in records
    )
