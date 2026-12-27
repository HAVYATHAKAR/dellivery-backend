# 🚚 Dellivery
### Intelligent Delivery Recovery. Smarter Customer Conversations.

<p align="center">
  <a href="https://dellivery-frontend.vercel.app/access">
    <img src="https://img.shields.io/badge/🚀%20LIVE%20DEMO-Open%20Dellivery-0F9D8A?style=for-the-badge" alt="Live Demo"/>
  </a>
  <img src="https://img.shields.io/badge/AI-GPT--OSS%2020B-14243A?style=for-the-badge" alt="AI"/>
  <img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Frontend-React-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React"/>
</p>

<p align="center">
  <strong>An AI-powered NDR management and delivery recovery platform that turns failed deliveries into intelligent customer conversations and actionable recovery workflows.</strong>
</p>

---

## 🌐 Live Application

**Experience Dellivery:** [Open Live Demo →](https://dellivery-frontend.vercel.app/access)

**Frontend:** Deployed on Vercel  
**Backend:** Python + FastAPI  
**AI Engine:** Groq-hosted OpenAI GPT-OSS 20B  
**Database:** SQLite  
**Integration:** TMS Sandbox API

> **Demo availability:** The current frontend is hosted on Vercel. Its backend demonstration environment uses a temporary Cloudflare Tunnel connected to the developer's machine. Backend availability therefore depends on that machine and tunnel being online. This is a demonstration deployment, not a permanent production service.

---

## 💡 The Problem

Failed deliveries and Non-Delivery Reports (NDRs) create operational challenges for logistics companies.

When a delivery fails:

- Customers may not know why their shipment was unsuccessful.
- Delivery attempts can be wasted due to poor coordination.
- Customer support teams face repetitive queries.
- Manual follow-ups increase operational costs.
- Unresolved shipments may eventually turn into Return-to-Origin (RTO) cases.

Traditional NDR management often depends on manual communication and fragmented operational workflows.

## ✨ Our Solution

**Dellivery transforms NDR management into an AI-assisted delivery recovery workflow.**

It connects logistics operations with intelligent customer conversations, multilingual intent recognition and controlled shipment actions.

Instead of simply notifying customers about failed deliveries, Dellivery understands their responses, gathers delivery preferences, requests explicit confirmation and coordinates eligible actions with the TMS.

Human operators can intervene whenever automated resolution is inappropriate or uncertain.

---

## 🚀 Key Features

### 🤖 AI-Assisted Customer Conversations
- Intelligent customer-message understanding.
- Groq-powered GPT-OSS 20B integration.
- Rule-first intent classification with LLM fallback.
- Structured intent extraction.
- Context-aware conversation handling.

### 🌍 Multilingual Communication
Designed to handle customer interactions in:
- English
- Hindi
- Hinglish
- Tamil

### 📦 Intelligent NDR Management
- NDR retrieval and intake.
- Shipment identification.
- Delivery failure reason handling.
- Customer reattempt scheduling.
- Address update workflows.
- Prepaid conversion.
- RTO management.
- Opt-out handling.

### 🛡️ Customer Consent and Safety
- Explicit customer confirmation before eligible shipment actions.
- Ambiguous confirmations are not treated as authorization.
- Unrecognized parcels are escalated.
- Duplicate-action prevention through idempotency.
- Uncertain TMS operations remain identifiable.
- Human takeover and release.

### 👨‍💻 Operations Dashboard
- NDR workbench.
- Customer conversation management.
- Operational metrics.
- Action-status monitoring.
- Human intervention.
- Shipment reconciliation.

### 🔍 TMS Integration
- NDR retrieval.
- Shipment status retrieval.
- Pincode serviceability.
- Reattempt and other supported shipment operations.
- Idempotency-aware write operations.
- Read-after-write reconciliation.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Customer] --> B[React Frontend]
    B --> C[FastAPI Backend]
    C --> D[Conversation Engine]
    D --> E[Rule-Based NLU]
    E --> F[Groq GPT-OSS 20B]
    D --> G[Customer Consent]
    G --> H[TMS Integration]
    H --> I[Shipment Operations]
    C --> J[SQLite Database]
    C --> K[Operations Dashboard]
    K --> L[Human Operator]
    L --> C
```

### Architecture Overview

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React, TypeScript, Vite | Customer chat and operations interface |
| Backend | Python, FastAPI | API services and business logic |
| AI | Groq GPT-OSS 20B | Ambiguous message interpretation |
| NLU | Python rule-based engine | Deterministic intent classification |
| Database | SQLite | Conversations, actions and event records |
| Integration | TMS REST API | Shipment and NDR operations |
| Deployment | Vercel, Docker, Cloudflare Tunnel | Frontend hosting and backend demonstration |

---

## 🔄 How Dellivery Works

1. **NDR Intake:** An unsuccessful delivery record is received through the TMS integration.
2. **Conversation Creation:** Dellivery retrieves relevant shipment information and initializes a customer conversation.
3. **Customer Communication:** The customer receives an appropriate delivery recovery message.
4. **Intent Recognition:** Rules and AI-assisted classification understand customer responses.
5. **Resolution Proposal:** Dellivery proposes an appropriate action such as reattempt, address update or another supported resolution.
6. **Customer Confirmation:** Explicit confirmation is obtained before the eligible shipment action.
7. **TMS Execution:** Dellivery submits the action using its idempotency mechanism.
8. **Reconciliation:** The system checks the TMS response and shipment state.
9. **Human Intervention:** Uncertain or exceptional cases can be escalated to an operator.

---

## 🧰 Technology Stack

### Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- React Router
- Recharts
- Lucide React

### Backend
- Python 3.12
- FastAPI
- SQLite
- Pydantic
- Uvicorn

### Artificial Intelligence
- Groq API
- OpenAI GPT-OSS 20B
- Rule-based NLU
- Structured LLM responses

### Infrastructure
- GitHub
- Vercel
- Docker
- Cloudflare Tunnel
- TMS Sandbox API

---

## 📂 Project Structure

```text
dellivery/
│
├── app/
│   ├── agent.py
│   ├── db.py
│   ├── intake.py
│   ├── llm.py
│   ├── main.py
│   ├── nlu.py
│   ├── reconcile.py
│   ├── replies.py
│   ├── settings.py
│   └── tms.py
│
├── docs/
│   └── api.md
│
├── scripts/
│   ├── evaluate_samples.py
│   ├── probe_tms.py
│   └── verify_writeback.py
│
├── tests/
│
├── reports/
│
├── frontend/
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## ⚙️ Local Setup

### Prerequisites

- Python 3.12+
- Node.js 22+
- Git
- pnpm
- A Groq API key
- TMS sandbox credentials

### 1. Clone the repository

```bash
git clone https://github.com/HAVYATHAKAR/dellivery-backend.git
cd dellivery-backend
```

Adjust the directory if your repository uses a different root folder.

### 2. Create a Python virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy the example file:

Windows:

```powershell
Copy-Item .env.example .env
```

Configure the required variables:

```env
TMS_API_KEY=your_tms_api_key
TMS_BASE_URL=your_tms_base_url

GROQ_API_KEY=your_groq_api_key
LLM_DEFAULT_MODEL=openai/gpt-oss-20b

ADMIN_TOKEN=your_admin_token
TENANT_TOKENS=your_tenant_token:default

LLM_CONFIG_ENCRYPTION_KEY=your_fernet_key

DB_PATH=ndr.db
POLL_TMS=false
ENABLE_EVAL_ENDPOINTS=false

ALLOWED_ORIGINS=http://localhost:5173
```

Never commit actual secrets to GitHub.

### 5. Start the backend

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

The API will be accessible at:

`http://localhost:8000`

Health check:

`http://localhost:8000/health`

---

## 🔌 API Overview

### Operations

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/ops/metrics` | Operational metrics |
| GET | `/api/ops/shipments` | NDR workbench data |
| GET | `/api/ops/conversations/{cid}` | Conversation details |
| POST | `/api/ops/conversations/{cid}/takeover` | Human takeover |
| POST | `/api/ops/conversations/{cid}/release` | Release takeover |
| POST | `/api/ops/conversations/{cid}/messages` | Operator message |
| POST | `/api/ops/conversations/{cid}/reconcile` | Read-only TMS reconciliation |
| POST | `/api/ops/conversations/{cid}/resolve` | Record verified action outcome |

Operations requests use the `X-Admin-Token` header.

### Customer Chat

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/chat/{cid}` | Retrieve chat history |
| POST | `/api/chat/{cid}` | Send customer message |

The conversation ID is a secret access link.

### AI Settings

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/settings/llm` | Retrieve configurations |
| POST | `/api/settings/llm/test` | Test provider credentials |
| PUT | `/api/settings/llm` | Save configuration |
| DELETE | `/api/settings/llm` | Delete configuration |
| GET | `/api/settings/llm/usage` | Retrieve usage statistics |

AI Settings requests use the `X-Tenant-Token` header.

For complete schemas and request examples, see [`docs/api.md`](docs/api.md).

---

## 🧪 Testing

Run the automated test suite:

```bash
python -m pytest -q
```

The project includes tests for:
- Conversation management.
- Intent classification.
- Customer consent.
- TMS integration.
- Idempotency.
- Reconciliation.
- API authentication.
- Human takeover.
- Operational safety.

Run the synthetic QA evaluation, if included in the project:

```bash
python -m scripts.run_qa
```

Run the local HTTP integration checks:

```bash
python -m scripts.local_smoke
```

Report actual test results for the version being executed.

---

## 🔐 Security and Operational Safety

Dellivery is designed around controlled operational actions.

- Customer consent is required before eligible shipment writes.
- Ambiguous messages are not treated as authorization.
- LLM responses cannot independently approve operations.
- Idempotency mechanisms help prevent duplicate shipment actions.
- Uncertain actions are escalated instead of being falsely marked successful.
- API credentials remain on the backend.
- Automatic TMS polling is disabled by default in the demonstration environment.

The current deployment is intended for controlled demonstration and testing, not unrestricted production customer operations.

---

## 🚀 Deployment

### Frontend
Hosted on Vercel.

### Backend
FastAPI application, designed to run using Docker with persistent database storage.

### Current Demonstration Setup
The live frontend is publicly accessible through Vercel. Backend connectivity currently uses a Cloudflare Quick Tunnel connected to the local development machine.

This temporary tunnel is not a permanent production hosting solution.

Before production deployment, configure:
- Persistent database storage.
- Stable backend hosting.
- HTTPS.
- Restricted CORS origins.
- Secure operator authentication.
- Monitoring and backups.
- Verified TMS write-back.

---

## 🛣️ Future Improvements

- Permanent backend hosting.
- Advanced operations analytics.
- Improved event-based monitoring.
- Expanded multilingual support.
- More comprehensive evaluation datasets.
- Secure multi-operator access.
- Additional logistics provider integrations.
- Further automation and recovery workflows.

---

## 🎯 Project Vision

Our goal with Dellivery is to make delivery recovery proactive rather than reactive.

By bringing together AI-assisted customer conversations, deterministic business rules and logistics system integration, we aim to reduce manual NDR handling, improve delivery recovery workflows and make logistics operations more efficient.

**Dellivery — Turning Failed Deliveries into Recovery Opportunities.**

---

## 📌 Links

- **Live Application:** https://dellivery-frontend.vercel.app/access
- **Backend Repository:** https://github.com/HAVYATHAKAR/dellivery-backend
- **Frontend Repository:** https://github.com/HAVYATHAKAR/dellivery-frontend

---

<p align="center">
  Made with ❤️ for smarter logistics and better delivery experiences.
</p>
