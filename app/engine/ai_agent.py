"""
RevPilot AI Decision Maker & Recovery Action Agent
Analyzes payment situations, recommends recovery actions, generates human-readable
rationale, and creates personalized recovery communication templates.
"""

from typing import Dict, Any, Tuple, Optional
import os
from app.models import RecoveryAction
from app.engine.scorer import calculate_recovery_score, normalize_failure_reason

# Optional Gemini LLM integration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

def decide_recovery_action(
    failure_reason: str,
    score: int,
    retry_count: int,
    previous_successful_payments: int,
    previous_failures: int,
    amount: float
) -> Tuple[RecoveryAction, str, str]:
    """
    Determines the optimal recovery action, AI rationale, and suggested timing window.
    
    Returns:
        (action: RecoveryAction, rationale: str, retry_window: str)
    """
    normalized_reason = normalize_failure_reason(failure_reason)

    # 1. Stop Recovery Conditions (Anti-fatigue & Fraud Prevention)
    if normalized_reason in ["suspected_fraud", "stolen_card", "lost_card", "blacklisted"]:
        rationale = (
            f"High security risk detected ({failure_reason}). "
            "RevPilot stopped all recovery actions immediately to prevent fraudulent activity and chargeback penalties."
        )
        return RecoveryAction.STOP_RECOVERY, rationale, "None"

    if retry_count >= 3:
        rationale = (
            f"Payment has already failed across {retry_count} prior attempts. "
            f"Recovery score degraded to {score}/100. Halting automated attempts to avoid gateway surcharge penalties."
        )
        return RecoveryAction.STOP_RECOVERY, rationale, "None"

    if score < 25 or normalized_reason in ["repeated_failures", "multiple_consecutive_declines"]:
        rationale = (
            f"Low recovery probability ({score}/100) and repeated failure pattern. "
            "Blindly retrying has near-zero success probability and wastes transaction fees. Recovery stopped."
        )
        return RecoveryAction.STOP_RECOVERY, rationale, "None"

    # 2. Update Payment Method Conditions
    if normalized_reason in ["card_expired", "expired_card", "payment_method_expired"]:
        rationale = (
            f"Failure caused by expired card credentials. "
            "Retrying the same card will guaranteed fail 100% of the time. "
            "RevPilot recommends requesting the customer to update their payment method or switch to UPI/Netbanking."
        )
        return RecoveryAction.UPDATE_PAYMENT_METHOD, rationale, "Immediate link sent"

    if normalized_reason in ["card_limit_exceeded", "international_transactions_disabled"]:
        rationale = (
            "Card issuer rejected the transaction due to card spending limit or disabled online/international flag. "
            "Recommended sending a one-click payment method update link."
        )
        return RecoveryAction.UPDATE_PAYMENT_METHOD, rationale, "Immediate link sent"

    # 3. Retry Now Conditions (Temporary technical glitch & high trust)
    if normalized_reason in ["network_timeout", "gateway_timeout"] and retry_count == 0:
        rationale = (
            f"Transient network/gateway timeout detected. Customer has strong trust history ({previous_successful_payments} past successes). "
            "Immediate retry recommended."
        )
        return RecoveryAction.RETRY_NOW, rationale, "Within 5 minutes"

    # 4. Retry Later Conditions (Bank temporary outages & Insufficient balance)
    if normalized_reason in ["bank_error", "bank_technical_error", "bank_server_down"]:
        rationale = (
            f"Bank core switch / server reported temporary unavailability. "
            "Customer reliability score is high. RevPilot schedules an automated retry after a short delay once bank clears backlog."
        )
        return RecoveryAction.RETRY_LATER, rationale, "In 2 hours"

    if normalized_reason in ["insufficient_balance", "insufficient_funds", "low_balance"]:
        if previous_successful_payments >= 3 and previous_failures <= 1:
            rationale = (
                f"Customer has a solid track record ({previous_successful_payments} successful payments). "
                "Insufficient balance is typically temporary (e.g., pay cycle or transfer pending). "
                "RevPilot schedules a retry after a short delay rather than canceling."
            )
            return RecoveryAction.RETRY_LATER, rationale, "Tomorrow at 9:00 AM"
        else:
            rationale = (
                "Insufficient balance with limited payment history. "
                "Recommended sending a gentle reminder notification with alternative payment options."
            )
            return RecoveryAction.SEND_REMINDER, rationale, "After 12 hours"

    # 5. Send Reminder Conditions (OTP expired, user distraction)
    if normalized_reason in ["otp_expired", "incorrect_cvv", "authentication_failed"]:
        rationale = (
            "Customer transaction dropped during verification/OTP stage. "
            "High intent detected. Sending a quick payment reminder with direct completion link."
        )
        return RecoveryAction.SEND_REMINDER, rationale, "Send within 15 minutes"

    # Fallback based on score
    if score >= 70:
        rationale = f"High recovery score ({score}/100). Scheduled smart retry."
        return RecoveryAction.RETRY_LATER, rationale, "In 4 hours"
    elif score >= 40:
        rationale = f"Moderate recovery score ({score}/100). Customer reminder recommended."
        return RecoveryAction.SEND_REMINDER, rationale, "In 6 hours"
    else:
        rationale = f"Low recovery score ({score}/100). Stopping active retries."
        return RecoveryAction.STOP_RECOVERY, rationale, "None"


def generate_recovery_communication(
    customer_name: str,
    amount: float,
    currency: str,
    action: RecoveryAction,
    failure_reason: str,
    payment_id: str
) -> Dict[str, str]:
    """
    Generates personalized multi-channel customer recovery messaging templates.
    """
    formatted_amount = f"{'₹' if currency == 'INR' else currency + ' '}{amount:,.2f}"
    
    if action == RecoveryAction.UPDATE_PAYMENT_METHOD:
        email_subject = f"Action Required: Update your payment method for order {payment_id}"
        email_body = (
            f"Hi {customer_name},\n\n"
            f"We noticed that your recent payment of {formatted_amount} could not be completed because your card appears to be expired or declined.\n\n"
            f"To keep your service uninterrupted, please take 30 seconds to update your card or choose UPI/Netbanking via the secure link below:\n\n"
            f"🔗 https://pay.revpilot.app/update/{payment_id}\n\n"
            f"Best regards,\nThe RevPilot Billing Team"
        )
        sms_body = (
            f"Hi {customer_name}, your payment of {formatted_amount} couldn't be processed (Card Expired). "
            f"Update your payment method in 1 click: https://pay.revpilot.app/update/{payment_id}"
        )
        channel = "EMAIL & SMS"

    elif action == RecoveryAction.SEND_REMINDER:
        email_subject = f"Gentle Reminder: Complete your payment of {formatted_amount}"
        email_body = (
            f"Hi {customer_name},\n\n"
            f"It looks like your payment of {formatted_amount} was interrupted (Reason: {failure_reason.replace('_', ' ').title()}).\n\n"
            f"No worries! You can complete your transaction securely in one click:\n\n"
            f"🔗 https://pay.revpilot.app/checkout/{payment_id}\n\n"
            f"If you need any assistance, simply reply to this email.\n\n"
            f"Warm regards,\nThe RevPilot Team"
        )
        sms_body = (
            f"Hi {customer_name}, finish your {formatted_amount} transaction here: "
            f"https://pay.revpilot.app/checkout/{payment_id} (RevPilot)"
        )
        channel = "WHATSAPP & EMAIL"

    elif action in [RecoveryAction.RETRY_NOW, RecoveryAction.RETRY_LATER]:
        email_subject = f"Payment update for your transaction ({payment_id})"
        email_body = (
            f"Hi {customer_name},\n\n"
            f"Your bank reported a temporary connection delay for your transaction of {formatted_amount}.\n\n"
            f"Our smart recovery system is handling this automatically so you don't have to re-enter anything. "
            f"We will notify you once the confirmation is received.\n\n"
            f"Thank you for your patience,\nRevPilot Billing"
        )
        sms_body = (
            f"Hi {customer_name}, we detected a temporary bank glitch for {formatted_amount}. "
            f"Our system is safely retrying it automatically."
        )
        channel = "GATEWAY_RETRY"

    else: # STOP_RECOVERY
        email_subject = f"Important notice regarding payment {payment_id}"
        email_body = (
            f"Hi {customer_name},\n\n"
            f"We were unable to process your payment of {formatted_amount} after multiple attempts.\n\n"
            f"Please reach out to support@revpilot.app or your bank for assistance.\n\n"
            f"RevPilot Support"
        )
        sms_body = f"Payment {payment_id} for {formatted_amount} could not be completed. Please contact support."
        channel = "NONE"

    return {
        "channel": channel,
        "email_subject": email_subject,
        "email_body": email_body,
        "sms_body": sms_body
    }


def analyze_payment_with_ai(
    failure_reason: str,
    previous_successful_payments: int,
    previous_failures: int,
    retry_count: int,
    amount: float,
    total_spent: float,
    customer_name: str,
    payment_id: str
) -> Dict[str, Any]:
    """
    Main entry point for AI analysis of a payment.
    Calculates score, decides action, produces rationale and communications.
    """
    score, score_breakdown = calculate_recovery_score(
        failure_reason=failure_reason,
        previous_successful_payments=previous_successful_payments,
        previous_failures=previous_failures,
        retry_count=retry_count,
        amount=amount,
        total_spent=total_spent
    )

    action, rationale, retry_window = decide_recovery_action(
        failure_reason=failure_reason,
        score=score,
        retry_count=retry_count,
        previous_successful_payments=previous_successful_payments,
        previous_failures=previous_failures,
        amount=amount
    )

    communications = generate_recovery_communication(
        customer_name=customer_name,
        amount=amount,
        currency="INR",
        action=action,
        failure_reason=failure_reason,
        payment_id=payment_id
    )

    # Optional Gemini LLM Reasoning Enrichment
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    if gemini_key:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            prompt = (
                f"You are RevPilot, an expert AI revenue recovery decision engine. "
                f"A transaction of INR {amount:,.2f} for customer '{customer_name}' failed due to '{failure_reason}'. "
                f"Customer history: {previous_successful_payments} past successes, {previous_failures} past failures. "
                f"Current retry attempt: {retry_count}. RevPilot assigned recovery score {score}/100 and action {action.value}. "
                f"Provide a concise, 2-sentence executive rationale explaining why this action maximizes revenue recovery and avoids payment gateway surcharges."
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            if response and response.text:
                rationale = response.text.strip()
        except Exception:
            # Fall back safely to deterministic rationale if API is unreachable or rate limited
            pass

    return {
        "recovery_score": score,
        "score_breakdown": score_breakdown,
        "recommended_action": action.value,
        "ai_reasoning": rationale,
        "suggested_retry_window": retry_window,
        "communications": communications
    }
