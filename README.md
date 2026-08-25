# RevPilot — AI Revenue Recovery Agent

![RevPilot](https://img.shields.io/badge/AI%20Agent-Active-emerald?style=for-the-badge&logo=openai)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)

> **RevPilot** is an intelligent AI-powered revenue recovery agent. Rather than blindly retrying every failed payment or behaving like a simple chatbot, RevPilot analyzes failed payments, inspects customer loyalty history and failure root causes, computes a predictive **Recovery Score (0–100)**, selects optimal recovery actions, and automates multi-channel customer workflows with full analytics.

---

## 1. Problem Statement & The "Why Retry Is Not Always The Answer" Philosophy

When a customer payment fails at the gateway (Razorpay, Stripe, etc.), businesses usually only receive a generic "Payment Failed" status. 

Blindly retrying every failed payment causes:
1. **Merchant Surcharge Penalties**: Repeatedly retrying dead-end cards or blocked accounts incurs additional payment gateway charges.
2. **Customer Irritation & Churn**: Spamming bank accounts or SMS notifications destroys user trust.
3. **Account Flagging**: Multiple consecutive declined transactions lead banks to flag merchant accounts.

### How RevPilot Solves This:
Different failure reasons require different precision recovery actions:
- **Low/Insufficient Balance** $\rightarrow$ Check customer history. If reliable, schedule a smart delayed retry (e.g. pay cycle / next business morning) rather than immediate failure.
- **Expired Card** $\rightarrow$ Retrying the same card has **0% success probability**. RevPilot immediately requests the customer to update their payment method or switch to UPI.
- **Temporary Bank / Gateway Glitch** $\rightarrow$ High recoverability. Schedule short delay retry or gateway switch.
- **Repeated Failures / Fraud Flags** $\rightarrow$ **STOP RECOVERY** to eliminate wasted gateway fees.

---

## 2. System Architecture & Product Flow

```
[ Failed Payment Event / Mock Razorpay Webhook ]
                     │
                     ▼
          [ RevPilot Ingestion API ]
                     │
                     ▼
       [ Customer & Failure Analyzer ]
                     │
                     ▼
      [ AI Recovery Score Engine (0-100) ]
                     │
                     ▼
      [ Decision Engine: Action Selection ]
    ┌──────────┬──────────────┬──────────────┬──────────────┐
    ▼          ▼              ▼              ▼              ▼
RETRY_NOW  RETRY_LATER  SEND_REMINDER  UPDATE_CARD   STOP_RECOVERY
    └──────────┴──────────────┼──────────────┴──────────────┘
                              ▼
        [ Autonomous Execution & Multi-Channel Copy ]
                              ▼
            [ SQLite Database & Audit Trail ]
                              ▼
          [ Real-Time Modern Web Dashboard ]
```

---

## 3. Core Features

- 🧠 **Hybrid AI Decision & Scoring Engine**:
  - Precision algorithm calculating 0–100 recovery probability score.
  - Exponential decay on repeat attempts (Attempt 1: -15, Attempt 2: -35, Attempt 3+: -65 $\rightarrow$ Auto Stop).
  - Generates clear, executive reasoning rationale ("Why did RevPilot recommend this?").
  - Generates tailored customer communication templates (Email, SMS, WhatsApp) with dynamic 1-click payment links.
- ⚡ **Autonomous Batch Recovery**:
  - One-click `Auto-Recover All` action executes optimal workflows for all pending failed payments simultaneously.
- 📊 **Executive Analytics & Live Charts**:
  - Total Failed Payments (₹), Potential Recovery (₹), Recovered Revenue (₹), Recovery Rate (%), and Saved Gateway Fees (₹).
  - Interactive Chart.js visualizations (Pipeline status doughnut, Failure reason breakdown).
- 🎲 **Razorpay Webhook & Outcome Simulator**:
  - Interactive modal to test simulated webhooks with custom inputs or specification presets (Rahul, Amit, Ravi, Neha).
  - Outcome simulator to realistically test bank retry successes or customer card updates based on recovery probability.
- 📝 **Full Chronological Audit Trail**:
  - Every status change, manual override, AI action, and gateway response is permanently logged.

---

## 4. Key Example Scenarios (From Project Spec)

| Customer | Amount | Failure Reason | AI Score | Recommended Action | AI Rationale |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **Rahul** | ₹2,999 | Low Balance | **87 / 100** | `RETRY_LATER` | Customer has 8 past wins and 0 fails. Insufficient balance is temporary; smart retry scheduled for tomorrow morning. |
| **Amit** | ₹4,999 | Card Expired | **72 / 100** | `UPDATE_PAYMENT_METHOD` | Expired card credentials. Retrying same card will fail 100% of the time. Send secure card update link. |
| **Ravi** | ₹899 | Bank Error | **91 / 100** | `RETRY_LATER` | Bank server down. High trust customer (12 wins). Retry scheduled in 2 hours after bank clears backlog. |
| **Neha** | ₹9,999 | Repeated Failures | **18 / 100** | `STOP_RECOVERY` | Low recovery probability & multiple declines. Stop automated attempts to save gateway surcharges. |

---

## 5. Technology Stack

- **Backend**: Python 3.11+, FastAPI, Uvicorn, Pydantic v2
- **Database**: SQLite with SQLAlchemy ORM
- **AI Layer**: Heuristic Scoring Matrix + Gemini API Agent Integration
- **Frontend**: Responsive SaaS Dashboard (HTML5, Tailwind CSS, Chart.js, Lucide Icons)
- **Testing**: Pytest, HTTPX

---

## 6. Installation & Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/yourusername/revpilot.git
cd revpilot_project
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. (Optional) Configure Environment Variables
Create a `.env` file in the project root if you want to configure custom settings or Google Gemini API:
```env
DATABASE_URL=sqlite:///./revpilot.db
GEMINI_API_KEY=your_gemini_api_key_here
```
*(Note: RevPilot includes a complete built-in heuristic decision engine and works 100% out-of-the-box offline without any API key required!)*

### 4. Run the Application
```bash
python main.py
```
Or with Uvicorn:
```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 5. Open the Web Dashboard
Navigate to:
```
http://127.0.0.1:8000
```

---

## 7. API Reference

### Payment Management
- `POST /api/payments/ingest` — Ingest a failed payment event from payment gateway.
- `GET /api/payments` — List payments with search and filtering by status, failure reason, and score tier.
- `GET /api/payments/{id}` — Get full payment case details, customer trust profile, AI reasoning, and audit logs.
- `POST /api/payments/{id}/analyze` — Force re-run AI analysis and scoring on a payment case.
- `POST /api/payments/{id}/execute` — Execute recommended or manual recovery action (`RETRY_NOW`, `RETRY_LATER`, `SEND_REMINDER`, `UPDATE_PAYMENT_METHOD`, `STOP_RECOVERY`).
- `POST /api/payments/batch-recover` — Autonomously execute optimal actions for all actionable failed payments.

### Analytics & Reporting
- `GET /api/analytics/summary` — Returns executive KPI metrics (Total Failed, Potential Recovery, Recovered Revenue, Recovery Rate %, Saved Fees) and chart datasets.

### Simulation & Demo
- `POST /api/simulation/webhook` — Simulate Razorpay/Stripe webhook payload.
- `POST /api/simulation/outcome` — Simulate resolution outcome (success/retry failure) based on recovery score.
- `POST /api/simulation/advance-all-outcomes` — Advance time and resolve outcomes for all pending cases in queue.
- `POST /api/simulation/generate-random-failure` — Ingest a realistic randomized payment failure scenario.
- `POST /api/simulation/seed` — Reset database to initial sample dataset.

---

## 8. Running Automated Tests

Run the test suite with:
```bash
python -m pytest -v
```

---

## 9. License

MIT License. Designed for intelligent revenue recovery and payment workflow automation.
