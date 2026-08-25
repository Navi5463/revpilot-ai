from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from app.models import RecoveryAction, PaymentStatus

# Customer Schemas
class CustomerBase(BaseModel):
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    previous_successful_payments: int = 0
    previous_failures: int = 0
    total_spent: float = 0.0

class CustomerCreate(CustomerBase):
    id: str

class CustomerResponse(CustomerBase):
    id: str
    trust_tier: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Recovery Log Schema
class RecoveryLogResponse(BaseModel):
    id: int
    payment_id: str
    action_taken: str
    execution_type: str
    status_before: Optional[str] = None
    status_after: Optional[str] = None
    result: str
    notes: Optional[str] = None
    communication_channel: Optional[str] = None
    communication_content: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Payment Ingestion Schema (Matches PDF sample input)
class PaymentIngestRequest(BaseModel):
    payment_id: str = Field(..., description="Unique payment transaction ID (e.g. PAY102)")
    customer: str = Field(..., description="Customer name or ID (e.g. Rahul)")
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    amount: float = Field(..., gt=0, description="Payment amount in INR (e.g. 2999)")
    currency: str = Field("INR", description="Currency code")
    failure_reason: str = Field(..., description="Reason for failure e.g. insufficient_balance, expired_card, bank_error")
    failure_code: Optional[str] = None
    previous_successful_payments: int = Field(0, ge=0)
    previous_failures: int = Field(0, ge=0)
    total_spent: Optional[float] = None

class PaymentResponse(BaseModel):
    id: str
    customer_id: str
    customer_name: Optional[str] = None
    amount: float
    currency: str
    failure_reason: str
    failure_code: Optional[str] = None
    status: str
    recovery_score: int
    recommended_action: str
    ai_reasoning: Optional[str] = None
    suggested_retry_window: Optional[str] = None
    retry_count: int
    max_retries: int
    created_at: datetime
    updated_at: datetime
    customer: Optional[CustomerResponse] = None
    logs: List[RecoveryLogResponse] = []

    model_config = ConfigDict(from_attributes=True)

# Action Execution Schema
class ActionExecuteRequest(BaseModel):
    action: Optional[RecoveryAction] = Field(None, description="Optional override action. Defaults to recommended_action.")
    execution_type: str = Field("MANUAL", description="'MANUAL' or 'AI_AUTONOMOUS'")
    notes: Optional[str] = None
    channel: Optional[str] = Field("EMAIL", description="Communication channel if sending reminder or card update")

class ActionExecuteResponse(BaseModel):
    payment_id: str
    action_taken: str
    previous_status: str
    current_status: str
    recovery_score: int
    message: str
    communication_preview: Optional[str] = None
    log_id: int

# Batch Recovery
class BatchRecoverRequest(BaseModel):
    min_score: int = Field(25, ge=0, le=100, description="Minimum recovery score to attempt recovery")
    force_all_pending: bool = Field(False, description="Process all actionable cases")

class BatchRecoverResponse(BaseModel):
    total_processed: int
    actions_taken: Dict[str, int]
    recovered_count: int
    stopped_count: int
    details: List[Dict[str, Any]]

# Outcome Simulation
class SimulateOutcomeRequest(BaseModel):
    payment_id: str
    force_result: Optional[str] = Field(None, description="'SUCCESS' or 'FAILED' (leave empty to simulate probabilistically based on score)")

# Analytics Summary Schema
class AnalyticsSummary(BaseModel):
    total_failed_payments: int
    total_failed_amount: float
    potential_recovery_amount: float
    recovered_amount: float
    recovery_rate_percentage: float
    active_recovery_count: int
    stopped_recovery_count: int
    saved_gateway_fees: float
    failure_reason_breakdown: List[Dict[str, Any]]
    status_distribution: List[Dict[str, Any]]
    score_tier_breakdown: List[Dict[str, Any]]
    recent_recovered_revenue: List[Dict[str, Any]]
