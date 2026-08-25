from datetime import datetime, timezone
import enum
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

def get_utc_now():
    return datetime.now(timezone.utc)

class RecoveryAction(str, enum.Enum):
    RETRY_NOW = "RETRY_NOW"
    RETRY_LATER = "RETRY_LATER"
    SEND_REMINDER = "SEND_REMINDER"
    UPDATE_PAYMENT_METHOD = "UPDATE_PAYMENT_METHOD"
    STOP_RECOVERY = "STOP_RECOVERY"

class PaymentStatus(str, enum.Enum):
    PENDING_ANALYSIS = "PENDING_ANALYSIS"
    ACTION_RECOMMENDED = "ACTION_RECOMMENDED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"
    REMINDER_SENT = "REMINDER_SENT"
    UPDATE_REQUESTED = "UPDATE_REQUESTED"
    RECOVERED = "RECOVERED"
    RECOVERY_STOPPED = "RECOVERY_STOPPED"
    FAILED_PERMANENTLY = "FAILED_PERMANENTLY"

class Customer(Base):
    __tablename__ = "customers"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(128), nullable=False)
    email = Column(String(128), nullable=True)
    phone = Column(String(32), nullable=True)
    previous_successful_payments = Column(Integer, default=0)
    previous_failures = Column(Integer, default=0)
    total_spent = Column(Float, default=0.0)
    trust_tier = Column(String(32), default="STANDARD")  # VIP, HIGH, STANDARD, AT_RISK
    created_at = Column(DateTime, default=get_utc_now)

    payments = relationship("Payment", back_populates="customer", cascade="all, delete-orphan")

class Payment(Base):
    __tablename__ = "payments"

    id = Column(String(64), primary_key=True, index=True)
    customer_id = Column(String(64), ForeignKey("customers.id"), nullable=False, index=True)
    customer_name = Column(String(128), nullable=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(8), default="INR")
    failure_reason = Column(String(128), nullable=False)
    failure_code = Column(String(64), nullable=True)
    status = Column(String(32), default=PaymentStatus.ACTION_RECOMMENDED.value, index=True)
    
    # AI Engine Outputs
    recovery_score = Column(Integer, default=50) # 0 to 100
    recommended_action = Column(String(32), default=RecoveryAction.RETRY_LATER.value)
    ai_reasoning = Column(Text, nullable=True)
    suggested_retry_window = Column(String(64), nullable=True) # e.g., "In 2 hours", "Tomorrow at 9 AM"
    
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    created_at = Column(DateTime, default=get_utc_now)
    updated_at = Column(DateTime, default=get_utc_now, onupdate=get_utc_now)

    customer = relationship("Customer", back_populates="payments")
    logs = relationship("RecoveryLog", back_populates="payment", cascade="all, delete-orphan", order_by="desc(RecoveryLog.created_at)")

class RecoveryLog(Base):
    __tablename__ = "recovery_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    payment_id = Column(String(64), ForeignKey("payments.id"), nullable=False, index=True)
    action_taken = Column(String(32), nullable=False)
    execution_type = Column(String(32), default="AI_AUTONOMOUS") # AI_AUTONOMOUS or MANUAL
    status_before = Column(String(32), nullable=True)
    status_after = Column(String(32), nullable=True)
    result = Column(String(32), default="PENDING") # SUCCESS, PENDING, FAILED
    notes = Column(Text, nullable=True)
    communication_channel = Column(String(32), nullable=True) # EMAIL, SMS, WHATSAPP, GATEWAY_RETRY, NONE
    communication_content = Column(Text, nullable=True)
    created_at = Column(DateTime, default=get_utc_now)

    payment = relationship("Payment", back_populates="logs")
