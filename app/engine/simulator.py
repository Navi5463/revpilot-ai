"""
RevPilot Simulation & Action Execution Engine
Handles workflow action execution, audit logging, realistic outcome simulation,
and dataset seeding.
"""

import random
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from app.database import init_db
from app.models import Payment, Customer, RecoveryLog, RecoveryAction, PaymentStatus
from app.engine.ai_agent import analyze_payment_with_ai, generate_recovery_communication
from app.engine.scorer import calculate_recovery_score

def get_now():
    return datetime.now(timezone.utc)

def execute_payment_action(
    payment: Payment,
    action: RecoveryAction,
    execution_type: str = "MANUAL",
    custom_notes: Optional[str] = None,
    channel: Optional[str] = None,
    db: Optional[Session] = None
) -> Dict[str, Any]:
    """
    Executes a chosen recovery action on a payment record, updates status,
    and logs the audit trail.
    """
    prev_status = payment.status
    comm_info = generate_recovery_communication(
        customer_name=payment.customer_name or "Customer",
        amount=payment.amount,
        currency=payment.currency,
        action=action,
        failure_reason=payment.failure_reason,
        payment_id=payment.id
    )
    
    actual_channel = channel or comm_info["channel"]
    comm_content = comm_info["email_body"] if "EMAIL" in actual_channel else comm_info["sms_body"]

    # Determine next status based on action
    if action == RecoveryAction.RETRY_NOW:
        new_status = PaymentStatus.RETRY_SCHEDULED.value
        note = custom_notes or "Immediate retry initiated via payment gateway switch."
    elif action == RecoveryAction.RETRY_LATER:
        new_status = PaymentStatus.RETRY_SCHEDULED.value
        note = custom_notes or f"Smart retry queued for window: {payment.suggested_retry_window or 'In 2-4 hours'}."
    elif action == RecoveryAction.SEND_REMINDER:
        new_status = PaymentStatus.REMINDER_SENT.value
        note = custom_notes or f"Recovery reminder dispatched via {actual_channel} with one-click payment link."
    elif action == RecoveryAction.UPDATE_PAYMENT_METHOD:
        new_status = PaymentStatus.UPDATE_REQUESTED.value
        note = custom_notes or f"Sent secure card update prompt via {actual_channel} (avoiding futile re-attempts on expired card)."
    elif action == RecoveryAction.STOP_RECOVERY:
        new_status = PaymentStatus.RECOVERY_STOPPED.value
        note = custom_notes or "Recovery halted by AI agent to eliminate gateway retry surcharges and prevent customer spam."
    else:
        new_status = PaymentStatus.ACTION_RECOMMENDED.value
        note = custom_notes or "Action noted."

    payment.status = new_status
    payment.updated_at = get_now()

    # Create Recovery Log
    log = RecoveryLog(
        payment_id=payment.id,
        action_taken=action.value,
        execution_type=execution_type,
        status_before=prev_status,
        status_after=new_status,
        result="PENDING" if new_status != PaymentStatus.RECOVERY_STOPPED.value else "HALTED",
        notes=note,
        communication_channel=actual_channel,
        communication_content=comm_content,
        created_at=get_now()
    )

    if db:
        db.add(log)
        db.commit()
        db.refresh(payment)
        db.refresh(log)

    return {
        "payment_id": payment.id,
        "action_taken": action.value,
        "previous_status": prev_status,
        "current_status": new_status,
        "recovery_score": payment.recovery_score,
        "message": note,
        "communication_preview": comm_content,
        "log_id": log.id if log.id else 1
    }


def simulate_payment_outcome(
    payment: Payment,
    force_result: Optional[str] = None,
    db: Optional[Session] = None
) -> Dict[str, Any]:
    """
    Simulates what happens after an action was executed (e.g. bank retry succeeds, customer updates card, or retry fails).
    """
    if payment.status in [PaymentStatus.RECOVERED.value, PaymentStatus.RECOVERY_STOPPED.value, PaymentStatus.FAILED_PERMANENTLY.value]:
        return {
            "payment_id": payment.id,
            "status": payment.status,
            "outcome": "NO_OP",
            "message": f"Payment is already in terminal status '{payment.status}'."
        }

    # Decide success or failure
    if force_result:
        is_success = (force_result.upper() == "SUCCESS")
    else:
        # Probabilistic resolution based on recovery score
        win_probability = payment.recovery_score / 100.0
        # If card expired and update was requested, give high conversion boost
        if payment.status == PaymentStatus.UPDATE_REQUESTED.value:
            win_probability = max(0.65, win_probability)
        is_success = (random.random() < win_probability)

    prev_status = payment.status

    if is_success:
        payment.status = PaymentStatus.RECOVERED.value
        payment.updated_at = get_now()
        
        # Update customer profile
        if payment.customer:
            payment.customer.previous_successful_payments += 1
            payment.customer.total_spent += payment.amount

        log = RecoveryLog(
            payment_id=payment.id,
            action_taken="OUTCOME_RESOLUTION",
            execution_type="SIMULATION",
            status_before=prev_status,
            status_after=PaymentStatus.RECOVERED.value,
            result="SUCCESS",
            notes=f"Payment of ₹{payment.amount:,.2f} successfully recovered!",
            communication_channel="SYSTEM",
            communication_content="Transaction approved by banking network.",
            created_at=get_now()
        )
        msg = f"Payment {payment.id} successfully RECOVERED! Revenue of ₹{payment.amount:,.2f} captured."
    else:
        payment.retry_count += 1
        
        if payment.retry_count >= payment.max_retries:
            payment.status = PaymentStatus.RECOVERY_STOPPED.value
            final_note = f"Reached maximum retry limit ({payment.max_retries}). AI Agent stopped further recovery attempts."
            result_str = "FAILED_MAX_RETRIES"
        else:
            payment.status = PaymentStatus.ACTION_RECOMMENDED.value
            final_note = f"Attempt {payment.retry_count} failed. AI Score recalculated with decay."
            result_str = "FAILED_RETRYING"

        # Recalculate score with new penalty
        new_score, _ = calculate_recovery_score(
            failure_reason=payment.failure_reason,
            previous_successful_payments=payment.customer.previous_successful_payments if payment.customer else 0,
            previous_failures=payment.customer.previous_failures if payment.customer else 0,
            retry_count=payment.retry_count,
            amount=payment.amount
        )
        payment.recovery_score = new_score
        payment.updated_at = get_now()

        log = RecoveryLog(
            payment_id=payment.id,
            action_taken="OUTCOME_RESOLUTION",
            execution_type="SIMULATION",
            status_before=prev_status,
            status_after=payment.status,
            result=result_str,
            notes=final_note,
            communication_channel="SYSTEM",
            communication_content="Transaction declined on subsequent retry attempt.",
            created_at=get_now()
        )
        msg = f"Recovery attempt failed. Current status: {payment.status}. Score adjusted to {new_score}/100."

    if db:
        db.add(log)
        db.commit()
        db.refresh(payment)

    return {
        "payment_id": payment.id,
        "previous_status": prev_status,
        "current_status": payment.status,
        "is_success": is_success,
        "recovery_score": payment.recovery_score,
        "message": msg
    }


def seed_database(db: Session) -> Dict[str, Any]:
    """
    Populate SQLite database with realistic seed data matching the project specification.
    """
    init_db()

    # Clear existing
    db.query(RecoveryLog).delete()
    db.query(Payment).delete()
    db.query(Customer).delete()
    db.commit()

    sample_customers = [
        Customer(
            id="CUST_RAHUL",
            name="Rahul Sharma",
            email="rahul.sharma@example.com",
            phone="+91 98765 43210",
            previous_successful_payments=8,
            previous_failures=0,
            total_spent=28400.0,
            trust_tier="HIGH"
        ),
        Customer(
            id="CUST_AMIT",
            name="Amit Patel",
            email="amit.patel@example.com",
            phone="+91 98234 56789",
            previous_successful_payments=5,
            previous_failures=1,
            total_spent=22500.0,
            trust_tier="HIGH"
        ),
        Customer(
            id="CUST_RAVI",
            name="Ravi Kumar",
            email="ravi.kumar@example.com",
            phone="+91 97112 34567",
            previous_successful_payments=12,
            previous_failures=0,
            total_spent=15600.0,
            trust_tier="VIP"
        ),
        Customer(
            id="CUST_NEHA",
            name="Neha Singh",
            email="neha.singh@example.com",
            phone="+91 96543 21098",
            previous_successful_payments=0,
            previous_failures=3,
            total_spent=0.0,
            trust_tier="AT_RISK"
        ),
        Customer(
            id="CUST_PRIYA",
            name="Priya Verma",
            email="priya.verma@example.com",
            phone="+91 99887 76655",
            previous_successful_payments=4,
            previous_failures=0,
            total_spent=8900.0,
            trust_tier="STANDARD"
        ),
        Customer(
            id="CUST_VIKRAM",
            name="Vikram Malhotra",
            email="vikram.m@example.com",
            phone="+91 98111 22334",
            previous_successful_payments=6,
            previous_failures=1,
            total_spent=54000.0,
            trust_tier="VIP"
        ),
        Customer(
            id="CUST_SUNITA",
            name="Sunita Rao",
            email="sunita.rao@example.com",
            phone="+91 91234 56780",
            previous_successful_payments=0,
            previous_failures=2,
            total_spent=0.0,
            trust_tier="AT_RISK"
        ),
        Customer(
            id="CUST_ARJUN",
            name="Arjun Mehta",
            email="arjun.mehta@example.com",
            phone="+91 93456 78901",
            previous_successful_payments=7,
            previous_failures=0,
            total_spent=31200.0,
            trust_tier="HIGH"
        ),
        Customer(
            id="CUST_ANANYA",
            name="Ananya Gupta",
            email="ananya.g@example.com",
            phone="+91 98711 22446",
            previous_successful_payments=9,
            previous_failures=0,
            total_spent=24000.0,
            trust_tier="HIGH"
        ),
        Customer(
            id="CUST_KARAN",
            name="Karan Oberoi",
            email="karan.o@example.com",
            phone="+91 99900 11223",
            previous_successful_payments=3,
            previous_failures=0,
            total_spent=18500.0,
            trust_tier="STANDARD"
        ),
    ]

    for c in sample_customers:
        db.add(c)
    db.commit()

    # Raw payment cases from PDF & realistic scenarios
    raw_cases = [
        {
            "id": "PAY101",
            "customer_id": "CUST_RAHUL",
            "customer_name": "Rahul Sharma",
            "amount": 2999.0,
            "failure_reason": "insufficient_balance",
            "failure_code": "INSUFFICIENT_FUNDS",
            "prev_success": 8,
            "prev_fail": 0,
            "total_spent": 28400.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY102",
            "customer_id": "CUST_AMIT",
            "customer_name": "Amit Patel",
            "amount": 4999.0,
            "failure_reason": "expired_card",
            "failure_code": "EXPIRED_CARD",
            "prev_success": 5,
            "prev_fail": 1,
            "total_spent": 22500.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY103",
            "customer_id": "CUST_RAVI",
            "customer_name": "Ravi Kumar",
            "amount": 899.0,
            "failure_reason": "bank_error",
            "failure_code": "BANK_SERVER_DOWN",
            "prev_success": 12,
            "prev_fail": 0,
            "total_spent": 15600.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY104",
            "customer_id": "CUST_NEHA",
            "customer_name": "Neha Singh",
            "amount": 9999.0,
            "failure_reason": "repeated_failures",
            "failure_code": "MULTIPLE_DECLINES",
            "prev_success": 0,
            "prev_fail": 3,
            "total_spent": 0.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY105",
            "customer_id": "CUST_PRIYA",
            "customer_name": "Priya Verma",
            "amount": 1499.0,
            "failure_reason": "otp_expired",
            "failure_code": "AUTHENTICATION_TIMEOUT",
            "prev_success": 4,
            "prev_fail": 0,
            "total_spent": 8900.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY106",
            "customer_id": "CUST_VIKRAM",
            "customer_name": "Vikram Malhotra",
            "amount": 14999.0,
            "failure_reason": "card_limit_exceeded",
            "failure_code": "LIMIT_EXCEEDED",
            "prev_success": 6,
            "prev_fail": 1,
            "total_spent": 54000.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY107",
            "customer_id": "CUST_SUNITA",
            "customer_name": "Sunita Rao",
            "amount": 6499.0,
            "failure_reason": "suspected_fraud",
            "failure_code": "HIGH_RISK_FLAG",
            "prev_success": 0,
            "prev_fail": 2,
            "total_spent": 0.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        {
            "id": "PAY108",
            "customer_id": "CUST_ARJUN",
            "customer_name": "Arjun Mehta",
            "amount": 3200.0,
            "failure_reason": "network_timeout",
            "failure_code": "GATEWAY_TIMEOUT",
            "prev_success": 7,
            "prev_fail": 0,
            "total_spent": 31200.0,
            "status": PaymentStatus.ACTION_RECOMMENDED.value
        },
        # Already Recovered Cases for realistic initial dashboard metrics
        {
            "id": "PAY109",
            "customer_id": "CUST_ANANYA",
            "customer_name": "Ananya Gupta",
            "amount": 48000.0,
            "failure_reason": "insufficient_balance",
            "failure_code": "INSUFFICIENT_FUNDS",
            "prev_success": 9,
            "prev_fail": 0,
            "total_spent": 24000.0,
            "status": PaymentStatus.RECOVERED.value
        },
        {
            "id": "PAY110",
            "customer_id": "CUST_KARAN",
            "customer_name": "Karan Oberoi",
            "amount": 48000.0,
            "failure_reason": "bank_error",
            "failure_code": "BANK_SERVER_DOWN",
            "prev_success": 3,
            "prev_fail": 0,
            "total_spent": 18500.0,
            "status": PaymentStatus.RECOVERED.value
        }
    ]

    for item in raw_cases:
        ai_res = analyze_payment_with_ai(
            failure_reason=item["failure_reason"],
            previous_successful_payments=item["prev_success"],
            previous_failures=item["prev_fail"],
            retry_count=0,
            amount=item["amount"],
            total_spent=item["total_spent"],
            customer_name=item["customer_name"],
            payment_id=item["id"]
        )

        p = Payment(
            id=item["id"],
            customer_id=item["customer_id"],
            customer_name=item["customer_name"],
            amount=item["amount"],
            currency="INR",
            failure_reason=item["failure_reason"],
            failure_code=item["failure_code"],
            status=item["status"],
            recovery_score=ai_res["recovery_score"],
            recommended_action=ai_res["recommended_action"],
            ai_reasoning=ai_res["ai_reasoning"],
            suggested_retry_window=ai_res["suggested_retry_window"],
            retry_count=0,
            max_retries=3,
            created_at=get_now(),
            updated_at=get_now()
        )
        db.add(p)
        db.flush()

        # Add initial ingestion audit log
        init_log = RecoveryLog(
            payment_id=p.id,
            action_taken="INGEST_FAILED_PAYMENT",
            execution_type="SYSTEM",
            status_before="FAILED_AT_GATEWAY",
            status_after=p.status,
            result="INITIALIZED",
            notes=f"Payment failure ingested from Razorpay. AI assigned score {p.recovery_score}/100 and recommended {p.recommended_action}.",
            communication_channel="GATEWAY",
            communication_content=None,
            created_at=get_now()
        )
        db.add(init_log)

        # If already recovered, add the recovery log
        if item["status"] == PaymentStatus.RECOVERED.value:
            rec_log = RecoveryLog(
                payment_id=p.id,
                action_taken="SMART_RETRY",
                execution_type="AI_AUTONOMOUS",
                status_before=PaymentStatus.RETRY_SCHEDULED.value,
                status_after=PaymentStatus.RECOVERED.value,
                result="SUCCESS",
                notes=f"Autonomous recovery completed successfully. ₹{p.amount:,.2f} recovered.",
                communication_channel="SYSTEM",
                communication_content="Gateway retry succeeded.",
                created_at=get_now()
            )
            db.add(rec_log)

    db.commit()

    return {
        "status": "success",
        "message": f"Seeded {len(sample_customers)} customers and {len(raw_cases)} payments."
    }
