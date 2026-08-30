import pytest
from fastapi.testclient import TestClient
from main import app
from app.database import init_db
from app.engine.scorer import calculate_recovery_score, normalize_failure_reason
from app.engine.ai_agent import decide_recovery_action, analyze_payment_with_ai
from app.models import RecoveryAction

# Initialize DB tables for testing
init_db()
client = TestClient(app)

def test_normalization():
    assert normalize_failure_reason("Insufficient Balance") == "insufficient_balance"
    assert normalize_failure_reason("Card Expired") == "card_expired"
    assert normalize_failure_reason("Bank Server Down") == "bank_error"
    assert normalize_failure_reason("Suspected Fraud") == "suspected_fraud"

def test_scoring_spec_examples():
    # Example 1 - Rahul (Insufficient Balance, 8 wins, 0 fail) -> High Score
    score_rahul, _ = calculate_recovery_score("insufficient_balance", previous_successful_payments=8, previous_failures=0)
    assert score_rahul >= 80, f"Expected high score for Rahul, got {score_rahul}"
    action_rahul, _, _ = decide_recovery_action("insufficient_balance", score_rahul, 0, 8, 0, 2999)
    assert action_rahul in [RecoveryAction.RETRY_LATER, RecoveryAction.RETRY_NOW]

    # Example 2 - Amit (Card Expired) -> Action MUST be UPDATE_PAYMENT_METHOD
    score_amit, _ = calculate_recovery_score("expired_card", previous_successful_payments=5, previous_failures=1)
    action_amit, _, _ = decide_recovery_action("expired_card", score_amit, 0, 5, 1, 4999)
    assert action_amit == RecoveryAction.UPDATE_PAYMENT_METHOD

    # Example 3 - Ravi (Bank Error, 12 wins, 0 fail) -> High Score (~90+)
    score_ravi, _ = calculate_recovery_score("bank_error", previous_successful_payments=12, previous_failures=0)
    assert score_ravi >= 88
    action_ravi, _, _ = decide_recovery_action("bank_error", score_ravi, 0, 12, 0, 899)
    assert action_ravi in [RecoveryAction.RETRY_LATER, RecoveryAction.RETRY_NOW]

    # Example 4 - Neha (Repeated Failures, 0 wins, 3 fails) -> Low score & Stop Recovery
    score_neha, _ = calculate_recovery_score("repeated_failures", previous_successful_payments=0, previous_failures=3)
    assert score_neha < 25
    action_neha, _, _ = decide_recovery_action("repeated_failures", score_neha, 0, 0, 3, 9999)
    assert action_neha == RecoveryAction.STOP_RECOVERY

def test_retry_decay_anti_fatigue():
    # Attempt 0 -> high
    s0, _ = calculate_recovery_score("insufficient_balance", 4, 0, retry_count=0)
    # Attempt 1 -> moderate
    s1, _ = calculate_recovery_score("insufficient_balance", 4, 0, retry_count=1)
    # Attempt 3 -> collapsed score
    s3, _ = calculate_recovery_score("insufficient_balance", 4, 0, retry_count=3)
    
    assert s0 > s1 > s3
    assert s3 < 30
    
    # After 3 failed attempts, action MUST be STOP_RECOVERY
    action_fatigued, _, _ = decide_recovery_action("insufficient_balance", s3, retry_count=3, previous_successful_payments=4, previous_failures=0, amount=2000)
    assert action_fatigued == RecoveryAction.STOP_RECOVERY

def test_api_endpoints():
    # 1. Reset / Seed database
    res = client.post("/api/simulation/seed")
    assert res.status_code == 200

    # 2. Get Analytics Summary
    res = client.get("/api/analytics/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["total_failed_payments"] > 0
    assert data["total_failed_amount"] > 0
    assert "recovery_rate_percentage" in data

    # 3. List Payments
    res = client.get("/api/payments")
    assert res.status_code == 200
    payments = res.json()
    assert len(payments) >= 4

    # 4. Ingest new payment
    new_pay = {
        "payment_id": "TEST_PAY_999",
        "customer": "Test User",
        "amount": 3500.0,
        "failure_reason": "insufficient_balance",
        "previous_successful_payments": 6,
        "previous_failures": 0
    }
    res = client.post("/api/payments/ingest", json=new_pay)
    assert res.status_code == 201
    ingested = res.json()
    assert ingested["id"] == "TEST_PAY_999"
    assert ingested["recovery_score"] >= 75

    # 5. Execute Action on new payment
    res = client.post("/api/payments/TEST_PAY_999/execute", json={"execution_type": "MANUAL"})
    assert res.status_code == 200
    action_data = res.json()
    assert action_data["current_status"] in ["RETRY_SCHEDULED", "REMINDER_SENT"]

    # 6. Simulate Outcome (Forced success)
    res = client.post("/api/simulation/outcome", json={"payment_id": "TEST_PAY_999", "force_result": "SUCCESS"})
    assert res.status_code == 200
    outcome_data = res.json()
    assert outcome_data["current_status"] == "RECOVERED"
    assert outcome_data["is_success"] is True

    # 7. Batch Recovery
    res = client.post("/api/payments/batch-recover", json={"min_score": 25, "force_all_pending": True})
    assert res.status_code == 200
    batch_res = res.json()
    assert "total_processed" in batch_res

    # 8. Re-analyze payment
    res = client.post("/api/payments/TEST_PAY_999/analyze")
    assert res.status_code == 200
    analyzed = res.json()
    assert "recovery_score" in analyzed

    # 9. List Customers Directory
    res = client.get("/api/payments/directory/customers")
    assert res.status_code == 200
    customers = res.json()
    assert len(customers) > 0
    assert "trust_tier" in customers[0]

    # 10. List Audit Logs
    res = client.get("/api/payments/directory/logs")
    assert res.status_code == 200
    logs = res.json()
    assert len(logs) > 0

    # 11. Generate Random Failure
    res = client.post("/api/simulation/generate-random-failure")
    assert res.status_code == 200
    random_pay = res.json()
    assert random_pay["id"].startswith("PAY_")

    # 12. Advance all outcomes
    res = client.post("/api/simulation/advance-all-outcomes")
    assert res.status_code == 200
    adv_res = res.json()
    assert "processed_count" in adv_res

    # 13. Ingest Duplicate Payment (should fail with 400)
    res = client.post("/api/payments/ingest", json=new_pay)
    assert res.status_code == 400

    # 14. Delete payment
    res = client.delete("/api/payments/TEST_PAY_999")
    assert res.status_code == 200

