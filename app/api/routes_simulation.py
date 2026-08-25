import random
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Payment, Customer, PaymentStatus
from app.schemas import PaymentIngestRequest, SimulateOutcomeRequest, PaymentResponse
from app.engine.simulator import simulate_payment_outcome, seed_database
from app.api.routes_payments import ingest_failed_payment

router = APIRouter(prefix="/simulation", tags=["Simulation"])

@router.post("/seed")
def seed_data(db: Session = Depends(get_db)):
    """Seed sample realistic payment failure dataset."""
    result = seed_database(db)
    return result

@router.post("/webhook", response_model=PaymentResponse)
def simulate_razorpay_webhook(payload: PaymentIngestRequest, db: Session = Depends(get_db)):
    """
    Simulate receiving a failed payment webhook payload from Razorpay or Stripe.
    Example:
    {
      "payment_id": "PAY102",
      "customer": "Rahul",
      "amount": 2999,
      "failure_reason": "insufficient_balance",
      "previous_successful_payments": 8,
      "previous_failures": 0
    }
    """
    return ingest_failed_payment(payload=payload, db=db)

@router.post("/outcome")
def simulate_outcome(payload: SimulateOutcomeRequest, db: Session = Depends(get_db)):
    """
    Simulate resolution outcome for a single payment case (e.g. customer responds or bank succeeds).
    """
    payment = db.query(Payment).filter(Payment.id == payload.payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail=f"Payment '{payload.payment_id}' not found.")

    res = simulate_payment_outcome(payment=payment, force_result=payload.force_result, db=db)
    return res

@router.post("/advance-all-outcomes")
def advance_all_active_outcomes(db: Session = Depends(get_db)):
    """
    Simulates resolution for ALL currently pending / active recovery cases in the queue.
    """
    active_payments = db.query(Payment).filter(
        Payment.status.in_([
            PaymentStatus.RETRY_SCHEDULED.value,
            PaymentStatus.REMINDER_SENT.value,
            PaymentStatus.UPDATE_REQUESTED.value
        ])
    ).all()

    results = []
    for p in active_payments:
        res = simulate_payment_outcome(payment=p, force_result=None, db=db)
        results.append(res)

    return {
        "processed_count": len(active_payments),
        "results": results
    }

@router.post("/generate-random-failure", response_model=PaymentResponse)
def generate_random_payment_failure(db: Session = Depends(get_db)):
    """
    Generates a realistic random failed payment scenario and ingests it.
    """
    names = [
        "Siddharth Roy", "Deepika Padukone", "Rohan Das", "Pooja Hegde", 
        "Manish Sisodia", "Tanvi Shah", "Gaurav Sen", "Meera Nair", "Aakash Jain"
    ]
    reasons = [
        ("insufficient_balance", "INSUFFICIENT_FUNDS"),
        ("expired_card", "EXPIRED_CARD"),
        ("bank_error", "BANK_SERVER_DOWN"),
        ("otp_expired", "AUTHENTICATION_TIMEOUT"),
        ("card_limit_exceeded", "LIMIT_EXCEEDED"),
        ("network_timeout", "GATEWAY_TIMEOUT")
    ]
    
    name = random.choice(names)
    reason, code = random.choice(reasons)
    amount = round(random.uniform(799, 14999), 2)
    pay_id = f"PAY_{uuid.uuid4().hex[:6].upper()}"
    prev_success = random.randint(0, 10)
    prev_fail = random.randint(0, 2)

    req = PaymentIngestRequest(
        payment_id=pay_id,
        customer=name,
        customer_email=f"{name.lower().replace(' ', '.')}@example.com",
        customer_phone="+91 98" + "".join([str(random.randint(0, 9)) for _ in range(8)]),
        amount=amount,
        currency="INR",
        failure_reason=reason,
        failure_code=code,
        previous_successful_payments=prev_success,
        previous_failures=prev_fail,
        total_spent=prev_success * amount
    )

    return ingest_failed_payment(payload=req, db=db)
