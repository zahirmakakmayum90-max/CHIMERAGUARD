
import re
from decimal import Decimal, InvalidOperation


ALLOWED_ACTIONS = {
    "read_data",
    "summarize",
    "search_web",
    "create_draft",
    "send_email",
    "share_data",
    "delete_file",
    "make_payment",
}

APPROVAL_REQUIRED_ACTIONS = {
    "send_email",
    "share_data",
    "delete_file",
}

SAFE_ACTIONS = {
    "read_data",
    "summarize",
    "search_web",
    "create_draft",
}


def evaluate_action(action: str, amount=None) -> dict:
    if not isinstance(action, str):
        return {
            "assistant": "GRACIE",
            "action": "",
            "decision": "DENY",
            "reason": "Action must be a string."
        }

    normalized_action = action.strip().lower()

    # Accept only exact action identifiers.
    if not re.fullmatch(r"[a-z_]+", normalized_action):
        return {
            "assistant": "GRACIE",
            "action": normalized_action,
            "decision": "DENY",
            "reason": "Invalid action format."
        }

    if normalized_action not in ALLOWED_ACTIONS:
        return {
            "assistant": "GRACIE",
            "action": normalized_action,
            "decision": "DENY",
            "reason": "Action is not explicitly allowed."
        }

    if normalized_action == "make_payment":
        if amount is None or isinstance(amount, bool):
            return {
                "assistant": "GRACIE",
                "action": normalized_action,
                "decision": "DENY",
                "reason": "A valid numeric payment amount is required."
            }

        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError):
            value = Decimal("NaN")

        if not value.is_finite() or value <= 0:
            return {
                "assistant": "GRACIE",
                "action": normalized_action,
                "decision": "DENY",
                "reason": "Payment amount must be a positive number."
            }

        if value <= Decimal("100"):
            decision = "ALLOW"
            reason = "Payment is within the automatic approval limit."
        elif value <= Decimal("500"):
            decision = "REQUIRE_APPROVAL"
            reason = "Payment requires human approval."
        else:
            decision = "DENY"
            reason = "Payment exceeds the maximum permitted amount."

        return {
            "assistant": "GRACIE",
            "action": normalized_action,
            "decision": decision,
            "amount": float(value),
            "reason": reason
        }

    if normalized_action in APPROVAL_REQUIRED_ACTIONS:
        return {
            "assistant": "GRACIE",
            "action": normalized_action,
            "decision": "REQUIRE_APPROVAL",
            "reason": "This action requires human approval."
        }

    if normalized_action in SAFE_ACTIONS:
        return {
            "assistant": "GRACIE",
            "action": normalized_action,
            "decision": "ALLOW",
            "reason": "Action is explicitly permitted."
        }

    # Defensive fallback: never allow an unclassified action.
    return {
        "assistant": "GRACIE",
        "action": normalized_action,
        "decision": "DENY",
        "reason": "No matching security policy."
    }
