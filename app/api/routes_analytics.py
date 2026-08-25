from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import Payment, RecoveryLog, PaymentStatus, RecoveryAction
from app.schemas import AnalyticsSummary

router = APIRouter(prefix="/analytics", tags=["Analytics"])

@router.get("/summary", response_model=AnalyticsSummary)
def get_analytics_summary(db: Session = Depends(get_db)):
    """
    Returns executive KPI metrics and chart series for the RevPilot Dashboard.
    """
    payments = db.query(Payment).all()

    total_failed_payments = len(payments)
    total_failed_amount = sum(p.amount for p in payments)
    
    recovered_payments = [p for p in payments if p.status == PaymentStatus.RECOVERED.value]
    recovered_amount = sum(p.amount for p in recovered_payments)

    # Potential recovery: non-recovered payments with score >= 30
    potential_payments = [
        p for p in payments 
        if p.status not in [PaymentStatus.RECOVERED.value, PaymentStatus.RECOVERY_STOPPED.value, PaymentStatus.FAILED_PERMANENTLY.value] 
        and p.recovery_score >= 30
    ]
    potential_recovery_amount = sum(p.amount for p in potential_payments)

    recovery_rate_percentage = round((recovered_amount / total_failed_amount * 100.0), 1) if total_failed_amount > 0 else 0.0

    active_recovery_count = len([
        p for p in payments 
        if p.status in [PaymentStatus.ACTION_RECOMMENDED.value, PaymentStatus.RETRY_SCHEDULED.value, PaymentStatus.REMINDER_SENT.value, PaymentStatus.UPDATE_REQUESTED.value]
    ])

    stopped_recovery_count = len([
        p for p in payments 
        if p.status in [PaymentStatus.RECOVERY_STOPPED.value, PaymentStatus.FAILED_PERMANENTLY.value]
    ])

    # Estimated saved gateway fees (e.g. ₹25 per futile retry attempt stopped)
    saved_gateway_fees = stopped_recovery_count * 75.0

    # Failure Reason Breakdown
    reason_map = {}
    for p in payments:
        r_name = p.failure_reason.replace("_", " ").title()
        if r_name not in reason_map:
            reason_map[r_name] = {"reason": r_name, "total_count": 0, "total_amount": 0.0, "recovered_count": 0, "recovered_amount": 0.0}
        reason_map[r_name]["total_count"] += 1
        reason_map[r_name]["total_amount"] += p.amount
        if p.status == PaymentStatus.RECOVERED.value:
            reason_map[r_name]["recovered_count"] += 1
            reason_map[r_name]["recovered_amount"] += p.amount

    failure_reason_breakdown = []
    for r_data in reason_map.values():
        r_data["recovery_rate"] = round((r_data["recovered_count"] / r_data["total_count"] * 100.0), 1) if r_data["total_count"] > 0 else 0.0
        failure_reason_breakdown.append(r_data)

    # Status Distribution
    status_map = {}
    for p in payments:
        st = p.status.replace("_", " ").title()
        if st not in status_map:
            status_map[st] = {"status": st, "count": 0, "amount": 0.0}
        status_map[st]["count"] += 1
        status_map[st]["amount"] += p.amount
    
    status_distribution = list(status_map.values())

    # Score Tier Breakdown
    score_tiers = {
        "High Probability (70-100)": {"tier": "High Probability (70-100)", "count": 0, "amount": 0.0, "color": "#10B981"},
        "Medium Probability (40-69)": {"tier": "Medium Probability (40-69)", "count": 0, "amount": 0.0, "color": "#F59E0B"},
        "Low / Stop Recovery (<40)": {"tier": "Low / Stop Recovery (<40)", "count": 0, "amount": 0.0, "color": "#EF4444"}
    }
    for p in payments:
        if p.recovery_score >= 70:
            score_tiers["High Probability (70-100)"]["count"] += 1
            score_tiers["High Probability (70-100)"]["amount"] += p.amount
        elif p.recovery_score >= 40:
            score_tiers["Medium Probability (40-69)"]["count"] += 1
            score_tiers["Medium Probability (40-69)"]["amount"] += p.amount
        else:
            score_tiers["Low / Stop Recovery (<40)"]["count"] += 1
            score_tiers["Low / Stop Recovery (<40)"]["amount"] += p.amount

    score_tier_breakdown = list(score_tiers.values())

    # Recent Recovered Revenue logs
    recent_recovered = []
    logs = db.query(RecoveryLog).filter(RecoveryLog.result == "SUCCESS").order_by(RecoveryLog.created_at.desc()).limit(10).all()
    for l in logs:
        p = l.payment
        if p:
            recent_recovered.append({
                "payment_id": p.id,
                "customer": p.customer_name,
                "amount": p.amount,
                "recovered_at": l.created_at.strftime("%Y-%m-%d %H:%M"),
                "action": l.action_taken
            })

    return AnalyticsSummary(
        total_failed_payments=total_failed_payments,
        total_failed_amount=round(total_failed_amount, 2),
        potential_recovery_amount=round(potential_recovery_amount, 2),
        recovered_amount=round(recovered_amount, 2),
        recovery_rate_percentage=recovery_rate_percentage,
        active_recovery_count=active_recovery_count,
        stopped_recovery_count=stopped_recovery_count,
        saved_gateway_fees=saved_gateway_fees,
        failure_reason_breakdown=failure_reason_breakdown,
        status_distribution=status_distribution,
        score_tier_breakdown=score_tier_breakdown,
        recent_recovered_revenue=recent_recovered
    )
