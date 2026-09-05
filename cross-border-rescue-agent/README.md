# Cross-Border Payment Rescue Agent

**Predict. Detect. Diagnose. Optimize. Act.**
*An AI system that predicts, monitors, diagnoses, and recovers at-risk cross-border payments -- before and after they fail.*

Built for the **Razorpay Buildathon -- Track 3: AI Revenue Recovery**

---

## The Problem

Cross-border payments (UK -> India, UAE -> India, etc.) fail in ways that are **predictable but invisible**:

- Nobody warns a business *before* they send a payment that a specific route or time is risky.
- When a payment fails, nobody automatically explains why or recovers it.
- Razorpay has no easy way to tell whether a spike in failures is **one merchant's bad luck** or a **platform-wide systemic issue** (e.g. a banking partner degrading) affecting everyone at once.

## What This Solves

- **Merchants** get foresight before sending a payment (safest provider, safest time), an explainable diagnosis when something fails, and a recovery recommendation ranked by real Rs expected value -- not just success probability.
- **Razorpay's internal team** gets platform-wide visibility no single merchant could ever have, including a real-time, evidence-scored Incident Detector that tells the difference between an isolated glitch and a systemic problem.
- A **20,000-payment stress simulation** proves the system works at scale: Rs125.2Cr at risk -> Rs72.7Cr recovered (58.1%) with an honest 80.4% accuracy on automated recovery decisions.

---

## Two Views, One System

| | Merchant | Razorpay Internal |
|---|---|---|
| Sees | Only their own payments | All merchants, aggregated platform-wide |
| Core question | "Is MY payment okay?" | "Is the SYSTEM okay?" |

Access is enforced by the backend (role-gated login), not a UI toggle.

---

## Features

### Merchant View
- **Before Payment** -- Route Intelligence: ranks every provider by predicted risk, recommends the safest, suggests a better time to send if late-night is riskier.
- **After Payment** -- Full Payment Check: ML risk score -> anomaly detection -> automatic compliance flags -> **What-if Risk Analysis** (switch provider/time, see the risk drop) -> Gemini AI diagnosis with cited evidence and an alternative hypothesis -> deterministic Policy Engine decision (STOP / ESCALATE / PROCEED) -> recovery actions ranked by **real Rs expected value** (not just success %).
- **This Month & Alerts** -- 30-day recovery summary + smart alerts (recent failure spikes, live compliance flags, worsening corridors affecting this merchant).
- **Corridor Risk** and **Audit Trail**.

### Razorpay Internal View
- **AI Executive Briefing** -- Gemini reads live platform data and writes a plain-English bullet summary.
- **Real-Time Incident Detector** -- evidence-scored (merchant spread, provider concentration, time clustering, corridor deviation), not a hardcoded threshold. Fires when multiple merchants fail on the same corridor at once.
- **Recovery Funnel** -- the whole pipeline as one chart: failures -> STOP/ESCALATE/PROCEED -> recovered/not.
- **Corridor Risk Over Time** and **Money at Risk vs. Recovered** -- real 14-day line/area charts.
- **Cross-Merchant Correlation** (7d/30d) -- detects longer-term systemic shifts across merchants.
- **Compliance Case Queue**, **Live Activity Feed** (auto-refreshing background simulator), **Platform Recovery Performance**, **Policy Accuracy & Honesty Report**, **Merchant Leaderboard + Drill-down**.

### Real Razorpay Integration
A real test-mode **Order** is created via Razorpay's actual API. A real **Checkout** widget opens using Razorpay's own published test cards. Whether it succeeds or fails is decided by **Razorpay's real system** -- and that real result is fed straight into the live dashboard within seconds.

---

## Tech Stack

- **Frontend:** React (Vite), hand-built SVG charts, no chart library
- **Backend:** FastAPI (Python)
- **ML:** scikit-learn Random Forest risk model
- **AI Reasoning:** Google Gemini (evidence-constrained diagnosis + executive briefing), with graceful fallback if the API is unavailable
- **Payments:** Razorpay Python SDK + Razorpay Checkout.js (real test-mode)
- **Data:** Pandas / CSV, 20,000 synthetic payments with seeded, realistic risk and temporal patterns
- **Real-time:** Background asyncio task generating live synthetic payments every ~10-15s, including occasional realistic "incident bursts"

---

## Setup

### Backend

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt


This project requires a `.env` file in the project root with your own Gemini and Razorpay test-mode API credentials (not included in this repository for security reasons).

Generate the dataset and train the model (one-time):

python data/generate_batch.py
python data/add_merchants.py
python ml/risk_model.py
python run_batch_simulation.py


Run the backend:

uvicorn api.main:app --reload

Backend runs at http://127.0.0.1:8000

### Frontend

cd dashboard
npm install
npm run dev

Frontend runs at http://localhost:5173

---

## Demo Accounts

| Account | Username | Password | Access |
|---|---|---|---|
| Meridian Exports | meridian | merchant123 | Merchant -- own data only |
| Northwind Textiles | northwind | merchant123 | Merchant -- own data only |
| Bluepeak Freelance Hub | bluepeak | merchant123 | Merchant -- own data only |
| Sundar Agro Traders | sundar | merchant123 | Merchant -- own data only |
| Coastal Software Services | coastal | merchant123 | Merchant -- own data only |
| Razorpay Internal | razorpay_ops | internal123 | All merchants, aggregated |

Quick-login buttons on the sign-in screen let you switch between a Merchant and Razorpay Internal in one click.

## Razorpay Test Card

Real Razorpay test-mode Checkout (via **Send real test payment** in the Merchant view):
- Card: 4100 2800 0000 1007
- Any CVV, any future expiry
- At the mock bank step: type an **OTP with 4+ digits** for success, or **fewer than 4 digits** for failure -- this lets you choose the outcome live.

---

## Headline Result (20,000-payment batch simulation)

> **Rs125.2 crore was at risk. Rs72.7 crore was recovered -- a 58.1% recovery rate** -- while correctly stopping 1,182 unrecoverable cases, escalating 128 to human review, and maintaining an honest **80.4% accuracy** on automated recovery decisions.

**Honesty note:** the underlying payment dataset is synthetic -- Razorpay's own test-mode sandbox cannot generate this volume of real failures for anyone to test against. The ML model, anomaly engine, policy engine, recovery optimizer, and the one live Razorpay API integration are 100% real and independently verifiable.

---

## What's Deliberately Not Built

- **Closed-loop model retraining** -- a genuine roadmap idea, not faked for this build.
- **A chatbot interface** -- the AI stays embedded in the operational workflow (diagnosis, briefing) rather than a bolt-on chat window.
- **Full project rebrand** -- the "Predict -> Detect -> Diagnose -> Optimize -> Act" positioning is used in the pitch narrative without renaming the codebase.

---

## Team

Paleru Satwika Chowdary
