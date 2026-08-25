from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models import Payment, Customer, RecoveryAction, PaymentStatus, RecoveryLog
from app.schemas import (
    PaymentIngestRequest,
    PaymentResponse,
    ActionExecuteRequest,
    ActionExecuteResponse,
    BatchRecoverRequest,
    BatchRecoverResponse
)
from app.engine.ai_agent import analyze_payment_with_ai
from app.engine.simulator import execute_payment_action

router = APIRouter(prefix="/payments", tags=["Payments"])

def get_now():
    return datetime.now(timezone.utc)

@router.post("/ingest", response_model=PaymentResponse, status_code=201)
def ingest_failed_payment(payload: PaymentIngestRequest, db: Session = Depends(get_db)):
    """
    Ingest a failed payment event from payment gateway or webhook.
    Automatically runs AI analysis to compute Recovery Score and Recommended Action.
    """
    # 1. Check or create Customer record
    customer_id = f"CUST_{payload.customer.upper().replace(' ', '_')}"
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    
    if not customer:
        customer = Customer(
            id=customer_id,
            name=payload.customer,
            email=payload.customer_email or f"{payload.customer.lower().replace(' ', '.')}@example.com",
            phone=payload.customer_phone or "+91 98000 00000",
            previous_successful_payments=payload.previous_successful_payments,
            previous_failures=payload.previous_failures,
            total_spent=payload.total_spent or (payload.previous_successful_payments * 2500.0),
            trust_tier="HIGH" if payload.previous_successful_payments >= 5 else "STANDARD"
        )
        db.add(customer)
        db.flush()
    else:
        # Update customer counters if explicitly provided
        if payload.previous_successful_payments > customer.previous_successful_payments:
            customer.previous_successful_payments = payload.previous_successful_payments
        if payload.previous_failures > customer.previous_failures:
            customer.previous_failures = payload.previous_failures

    # Check if payment already exists
    existing_payment = db.query(Payment).filter(Payment.id == payload.payment_id).first()
    if existing_payment:
        raise HTTPException(status_code=400, detail=f"Payment with ID '{payload.payment_id}' already exists.")

    # 2. Run AI Engine Analysis
    ai_result = analyze_payment_with_ai(
        failure_reason=payload.failure_reason,
        previous_successful_payments=customer.previous_successful_payments,
        previous_failures=customer.previous_failures,
        retry_count=0,
        amount=payload.amount,
        total_spent=customer.total_spent,
        customer_name=customer.name,
        payment_id=payload.payment_id
    )

    # 3. Create Payment Record
    payment = Payment(
        id=payload.payment_id,
        customer_id=customer.id,
        customer_name=customer.name,
        amount=payload.amount,
        currency=payload.currency,
        failure_reason=payload.failure_reason,
        failure_code=payload.failure_code or payload.failure_reason.upper(),
        status=PaymentStatus.ACTION_RECOMMENDED.value,
        recovery_score=ai_result["recovery_score"],
        recommended_action=ai_result["recommended_action"],
        ai_reasoning=ai_result["ai_reasoning"],
        suggested_retry_window=ai_result["suggested_retry_window"],
        retry_count=0,
        max_retries=3,
        created_at=get_now(),
        updated_at=get_now()
    )
    db.add(payment)
    db.flush()

    # 4. Add Ingestion Audit Log
    log = RecoveryLog(
        payment_id=payment.id,
        action_taken="INGEST_FAILED_PAYMENT",
        execution_type="SYSTEM",
        status_before="FAILED_AT_GATEWAY",
        status_after=PaymentStatus.ACTION_RECOMMENDED.value,
        result="INITIALIZED",
        notes=f"Ingested from Gateway. AI Score: {payment.recovery_score}/100, Action: {payment.recommended_action}.",
        communication_channel="GATEWAY",
        created_at=get_now()
    )
    db.add(log)
    db.commit()
    db.refresh(payment)

    return payment


@router.get("", response_model=List[PaymentResponse])
def list_payments(
    status: Optional[str] = Query(None, description="Filter by payment status"),
    failure_reason: Optional[str] = Query(None, description="Filter by failure reason"),
    search: Optional[str] = Query(None, description="Search by customer name or payment ID"),
    score_tier: Optional[str] = Query(None, description="HIGH (>=70), MEDIUM (40-69), LOW (<40)"),
    db: Session = Depends(get_db)
):
    """
    List all payment cases with flexible search, filter, and sorting.
    """
    query = db.query(Payment)

    if status:
        query = query.filter(Payment.status == status)
    
    if failure_reason:
        query = query.filter(Payment.failure_reason.ilike(f"%{failure_reason}%"))

    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            (Payment.id.ilike(search_pattern)) | 
            (Payment.customer_name.ilike(search_pattern)) |
            (Payment.failure_reason.ilike(search_pattern))
        )

    if score_tier == "HIGH":
        query = query.filter(Payment.recovery_score >= 70)
    elif score_tier == "MEDIUM":
        query = query.filter(Payment.recovery_score >= 40, Payment.recovery_score < 70)
    elif score_tier == "LOW":
        query = query.filter(Payment.recovery_score < 40)

    payments = query.order_by(desc(Payment.created_at)).all()
    return payments


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment_details(payment_id: str, db: Session = Depends(get_db)):
    """
    Get detailed payment case with full customer profile, AI reasoning, and audit trail.
    """
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment '{payment_id}' not found.")
    return payment


@router.post("/{payment_id}/analyze", response_model=PaymentResponse)
def reanalyze_payment(payment_id: str, db: Session = Depends(get_db)):
    """
    Force re-run AI scoring and action decision engine for a payment case.
    """
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment '{payment_id}' not found.")

    cust = payment.customer
    prev_success = cust.previous_successful_payments if cust else 0
    prev_fail = cust.previous_failures if cust else 0
    tot_spent = cust.total_spent if cust else 0.0

    ai_result = analyze_payment_with_ai(
        failure_reason=payment.failure_reason,
        previous_successful_payments=prev_success,
        previous_failures=prev_fail,
        retry_count=payment.retry_count,
        amount=payment.amount,
        total_spent=tot_spent,
        customer_name=payment.customer_name or "Customer",
        payment_id=payment.id
    )

    payment.recovery_score = ai_result["recovery_score"]
    payment.recommended_action = ai_result["recommended_action"]
    payment.ai_reasoning = ai_result["ai_reasoning"]
    payment.suggested_retry_window = ai_result["suggested_retry_window"]
    payment.updated_at = get_now()

    log = RecoveryLog(
        payment_id=payment.id,
        action_taken="AI_REANALYSIS",
        execution_type="SYSTEM",
        status_before=payment.status,
        status_after=payment.status,
        result="SUCCESS",
        notes=f"AI Re-evaluation: Score={payment.recovery_score}/100, Action={payment.recommended_action}.",
        created_at=get_now()
    )
    db.add(log)
    db.commit()
    db.refresh(payment)

    return payment


@router.post("/{payment_id}/execute", response_model=ActionExecuteResponse)
def execute_action(
    payment_id: str,
    payload: ActionExecuteRequest,
    db: Session = Depends(get_db)
):
    """
    Execute recommended or manual recovery action on a payment case.
    """
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment '{payment_id}' not found.")

    target_action = payload.action or RecoveryAction(payment.recommended_action)
    result = execute_payment_action(
        payment=payment,
        action=target_action,
        execution_type=payload.execution_type,
        custom_notes=payload.notes,
        channel=payload.channel,
        db=db
    )

    return result


@router.post("/batch-recover", response_model=BatchRecoverResponse)
def batch_recover_payments(
    payload: BatchRecoverRequest,
    db: Session = Depends(get_db)
):
    """
    Autonomous AI Recovery Runner: Evaluates and executes optimal recovery actions
    for all actionable failed payments in batch.
    """
    query = db.query(Payment).filter(
        Payment.status.in_([
            PaymentStatus.ACTION_RECOMMENDED.value,
            PaymentStatus.PENDING_ANALYSIS.value
        ])
    )

    if not payload.force_all_pending:
        query = query.filter(Payment.recovery_score >= payload.min_score)

    actionable_payments = query.all()
    
    actions_taken = {}
    recovered_count = 0
    stopped_count = 0
    details = []

    for payment in actionable_payments:
        action = RecoveryAction(payment.recommended_action)
        res = execute_payment_action(
            payment=payment,
            action=action,
            execution_type="AI_AUTONOMOUS",
            custom_notes="Executed autonomously by RevPilot AI Agent batch recovery.",
            db=db
        )
        
        act_name = action.value
        actions_taken[act_name] = actions_taken.get(act_name, 0) + 1
        
        if act_name == RecoveryAction.STOP_RECOVERY.value:
            stopped_count += 1
        
        details.append({
            "payment_id": payment.id,
            "customer": payment.customer_name,
            "amount": payment.amount,
            "action": act_name,
            "score": payment.recovery_score,
            "status": payment.status
        })

    return {
        "total_processed": len(actionable_payments),
        "actions_taken": actions_taken,
        "recovered_count": recovered_count,
        "stopped_count": stopped_count,
        "details": details
    }


@router.delete("/{payment_id}")
def delete_payment(payment_id: str, db: Session = Depends(get_db)):
    """Delete a payment case."""
    payment = db.query(Payment).filter(Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    db.delete(payment)
    db.commit()
    return {"status": "success", "message": f"Payment {payment_id} deleted."}


@router.get("/directory/customers")
def list_customers(db: Session = Depends(get_db)):
    """List all customer accounts with trust metrics and lifetime spend."""
    customers = db.query(Customer).order_by(desc(Customer.total_spent)).all()
    results = []
    for c in customers:
        p_count = len(c.payments)
        results.append({
            "id": c.id,
            "name": c.name,
            "email": c.email,
            "phone": c.phone,
            "trust_tier": c.trust_tier,
            "previous_successful_payments": c.previous_successful_payments,
            "previous_failures": c.previous_failures,
            "total_spent": c.total_spent,
            "payment_count": p_count,
            "created_at": c.created_at
        })
    return results


@router.get("/directory/logs")
def list_recent_logs(limit: int = 50, db: Session = Depends(get_db)):
    """List chronological recovery logs across all payment cases."""
    logs = db.query(RecoveryLog).order_by(desc(RecoveryLog.created_at)).limit(limit).all()
    results = []
    for l in logs:
        p = l.payment
        results.append({
            "id": l.id,
            "payment_id": l.payment_id,
            "customer_name": p.customer_name if p else "N/A",
            "amount": p.amount if p else 0.0,
            "action_taken": l.action_taken,
            "execution_type": l.execution_type,
            "status_before": l.status_before,
            "status_after": l.status_after,
            "result": l.result,
            "notes": l.notes,
            "communication_channel": l.communication_channel,
            "created_at": l.created_at
        })
    return results

