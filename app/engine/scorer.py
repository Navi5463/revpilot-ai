"""
RevPilot AI Recovery Scoring Engine
Calculates recovery probability score (0-100) based on failure reason,
customer payment history, retry count, and risk parameters.
"""

from typing import Dict, Any, Tuple

# Base scores for different failure reasons
FAILURE_REASON_BASE_SCORES = {
    # Technical & Temporary Errors (High recoverability)
    "bank_error": 88,
    "bank_technical_error": 88,
    "bank_server_down": 88,
    "network_timeout": 86,
    "gateway_timeout": 85,
    "system_error": 82,

    # Balance & Fund Issues (Good recoverability with proper timing)
    "insufficient_balance": 78,
    "insufficient_funds": 78,
    "low_balance": 78,

    # User Input / Verification (Recoverable via direct reminder)
    "incorrect_cvv": 72,
    "otp_expired": 74,
    "otp_incorrect": 70,
    "authentication_failed": 68,

    # Payment Method Expired (Recoverable ONLY if updated, 0% on raw retry)
    "card_expired": 65,
    "expired_card": 65,
    "payment_method_expired": 65,

    # Limit / Config Issues (Medium recoverability)
    "card_limit_exceeded": 52,
    "transaction_limit_exceeded": 50,
    "international_transactions_disabled": 55,

    # Bank Declines (Low recoverability)
    "do_not_honor": 34,
    "bank_declined": 32,
    "account_frozen": 15,

    # Repeated / Fatigue (Very Low recoverability)
    "repeated_failures": 18,
    "multiple_consecutive_declines": 15,

    # Fraud & High Risk (Must Stop)
    "suspected_fraud": 5,
    "stolen_card": 2,
    "lost_card": 2,
    "blacklisted": 0,
}

def normalize_failure_reason(reason: str) -> str:
    """Normalize raw failure reason string to standard key."""
    cleaned = reason.lower().strip().replace(" ", "_").replace("-", "_")
    
    # Keyword based classification
    if any(k in cleaned for k in ["fraud", "stolen", "lost", "blacklist"]):
        return "suspected_fraud"
    if any(k in cleaned for k in ["repeat", "consecutive", "multiple_fail"]):
        return "repeated_failures"
    if any(k in cleaned for k in ["expire", "card_exp"]):
        return "card_expired"
    if any(k in cleaned for k in ["insufficient", "low_bal", "no_funds"]):
        return "insufficient_balance"
    if any(k in cleaned for k in ["server", "bank_err", "timeout", "tech_err", "gateway"]):
        return "bank_error"
    if any(k in cleaned for k in ["otp", "cvv", "auth_fail"]):
        return "otp_expired"
    if any(k in cleaned for k in ["limit"]):
        return "card_limit_exceeded"
    if any(k in cleaned for k in ["honor", "decline", "block"]):
        return "do_not_honor"
        
    return cleaned

def calculate_recovery_score(
    failure_reason: str,
    previous_successful_payments: int = 0,
    previous_failures: int = 0,
    retry_count: int = 0,
    amount: float = 0.0,
    total_spent: float = 0.0,
) -> Tuple[int, Dict[str, Any]]:
    """
    Calculate an AI recovery score (0 to 100) and return breakdown metrics.
    
    Returns:
        (score: int, breakdown: dict)
    """
    normalized_reason = normalize_failure_reason(failure_reason)
    base_score = FAILURE_REASON_BASE_SCORES.get(normalized_reason, 55)

    # 1. Customer Loyalty & Trust Adjustment
    total_attempts = previous_successful_payments + previous_failures
    if total_attempts > 0:
        success_ratio = previous_successful_payments / total_attempts
        if success_ratio >= 0.8:
            trust_bonus = 12  # Highly reliable customer
        elif success_ratio >= 0.5:
            trust_bonus = 5   # Average customer
        else:
            trust_bonus = -12 # Unreliable / high churn risk
    else:
        trust_bonus = 0  # First-time customer

    # Extra bonus for repeat successful transactions
    if previous_successful_payments >= 5:
        trust_bonus += 4

    # 2. Retry Attempt Decay (Fatigue Penalty)
    # RevPilot avoids blindly retrying: each failed retry steeply drops score
    if retry_count == 0:
        retry_penalty = 0
    elif retry_count == 1:
        retry_penalty = -15
    elif retry_count == 2:
        retry_penalty = -35
    else:
        retry_penalty = -65  # 3 or more retries -> score collapses

    # 3. High Failure History Penalty
    if previous_failures >= 3:
        retry_penalty -= 10

    # 4. Calculation and Clamping
    raw_score = base_score + trust_bonus + retry_penalty
    
    # Specific safety override for fraud/blacklist
    if normalized_reason in ["suspected_fraud", "stolen_card", "lost_card", "blacklisted"]:
        final_score = min(raw_score, 10)
    else:
        final_score = max(5, min(98, raw_score))

    breakdown = {
        "normalized_reason": normalized_reason,
        "base_score": base_score,
        "trust_bonus": trust_bonus,
        "retry_penalty": retry_penalty,
        "retry_count": retry_count,
        "success_ratio": round(previous_successful_payments / max(1, total_attempts), 2) if total_attempts > 0 else 1.0,
        "final_score": final_score,
        "risk_level": "LOW" if final_score >= 70 else ("MEDIUM" if final_score >= 40 else "HIGH")
    }

    return final_score, breakdown
