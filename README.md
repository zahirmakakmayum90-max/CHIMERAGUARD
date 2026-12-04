CHIMERAGUARD (GRACIE)

General-purpose Reasoning, Autonomous Coordination and Intelligence Engine built with FastAPI and SQLite. Enforces default-deny policy evaluation, payment amount thresholds (<=100 ALLOW, 101-500 REQUIRE_APPROVAL, >500 DENY), persistent SQLite approval workflows (PENDING -> APPROVED -> EXECUTED), and audit logging (simulated execution only).

Run tests: python -m pytest -v
Run server: python -m uvicorn main:app --reload
