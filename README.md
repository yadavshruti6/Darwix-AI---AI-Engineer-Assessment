# Darwix AI Engineer Assessment

An enterprise-grade AI platform demonstrating Grounded Retrieval-Augmented Generation (RAG), multilingual voice agents, realtime AI call insights, and an enterprise monitoring dashboard.

---

# Overview

This project implements all four assessment tasks:

- **Q1:** Knowledge-Grounded Voice Agent
- **Q2:** Production-Ready Knowledge Base
- **Q3:** Native-Language Voice Bots
- **Q4:** Realtime AI Insights & Agent Nudges

The platform is designed with production-oriented principles including grounded retrieval, confidence-based responses, metadata tracking, safe fallbacks, multilingual prompt engineering, and realtime signal detection.

---

# Features

## Knowledge Grounded Voice Agent

- FastAPI Voice Webhook
- Retrieval-Augmented Generation (RAG)
- Grounded Responses
- Confidence Scoring
- Human Escalation
- Unsupported Question Handling
- Swagger API Documentation

---

## Production Knowledge Base

- ChromaDB Vector Database
- Metadata-Based Retrieval
- Source Tracking
- Record IDs
- Versioning
- Confidence-Based Ranking
- PII Metadata Flags

---

## Multilingual Voice Agents

### Philippines (Ana)

- Taglish Support
- English Financial Terms
- po / opo Politeness
- Human Escalation
- Deepgram Nova-2 ASR

### Indonesia (Budi)

- Natural Bahasa Indonesia
- Financial Terminology
- Accent Tolerance
- Human Escalation
- Deepgram Nova-2 ASR

---

## Realtime AI Insights

- Compliance Gap Detection
- Missed Cross-Sell Detection
- Customer Frustration Detection
- Confidence Scoring
- Low Latency Signal Generation
- WebSocket Streaming

---

## Enterprise Dashboard

- Voice Agent Testing
- Knowledge Base Search
- Realtime Nudge Feed
- Health Monitoring
- API Documentation
- Light / Dark Theme

---

# Project Structure

```
darwix-ai-assessment/

│
├── q1_voice_agent/
│   └── webhook_server.py
│
├── q2_knowledge_base/
│   ├── kb_engine.py
│   └── test_retrieval.py
│
├── q3_multilingual_bots/
│   ├── prompts_ph.py
│   └── prompts_id.py
│
├── q4_realtime_nudges/
│   ├── live_nudges_server.py
│   └── simulate_call.py
│
├── chroma_db/
├── dashboard.html
├── config.py
├── requirements.txt
└── README.md
```

---

# System Architecture

```
                Voice Platform
                       │
                       ▼
             FastAPI Voice API (Q1)
                       │
                       ▼
          Retrieval-Augmented Generation
                       │
                       ▼
          ChromaDB Knowledge Base (Q2)
                       │
                       ▼
        Grounded Response + Source Citation



Live Audio Stream
        │
        ▼
Realtime Speech Processing
        │
        ▼
Signal Detection Engine
        │
        ├── Compliance
        ├── Cross Sell
        ├── Frustration
        ▼
Realtime Agent Nudges (Q4)
```

---

# Technology Stack

Backend

- Python
- FastAPI
- Uvicorn

Knowledge Base

- ChromaDB

Speech

- Deepgram

Documentation

- Swagger OpenAPI

Frontend

- HTML
- CSS
- JavaScript

---

# Installation

Clone Repository

```bash
git clone <repository-url>

cd darwix-ai-assessment
```

Create Virtual Environment

```bash
python -m venv .venv
```

Activate Environment

Windows

```powershell
.\.venv\Scripts\Activate.ps1
```

Install Dependencies

```bash
pip install -r requirements.txt
```

---

# Running the Project

## Voice Agent

```bash
python -m uvicorn q1_voice_agent.webhook_server:app --reload
```

Open

```
http://127.0.0.1:8000/docs
```

---

## Health Endpoint

```
http://127.0.0.1:8000/health
```

---

## Dashboard

```
http://127.0.0.1:8000/
```

---

## Knowledge Base Retrieval Test

```bash
python -m q2_knowledge_base.test_retrieval
```

---

## Realtime Nudges Server

```bash
python -m uvicorn q4_realtime_nudges.live_nudges_server:app --host 127.0.0.1 --port 8001 --reload
```

---

## Realtime Simulation

```bash
python -m q4_realtime_nudges.simulate_call
```

---

# API Endpoints

## Voice Agent

```
POST /voice/rag-tool
```

Grounded RAG endpoint returning verified responses or safe fallback.

---

## Health

```
GET /health
```

Returns application status, indexed documents, embedding model, uptime, and configuration details.

---

## WebSocket

```
WS /ws/live-call-stream
```

Realtime streaming endpoint for live insights and agent nudges.

---

# Functional Highlights

- Grounded AI Responses
- Retrieval-Augmented Generation
- Metadata-Based Retrieval
- Confidence Thresholds
- Human Escalation
- Source Attribution
- Enterprise Dashboard
- Multilingual Prompt Engineering
- Realtime Agent Assistance

---

# Test Results

## Knowledge Base

| Query | Status |
|-------|--------|
| Loan Eligibility | PASS |
| Startup Qualification | PASS |
| Required Documents | PASS |
| Out-of-Scope Credit Card Query | PASS |
| Early Repayment Terms | PASS |

---

## Voice Agent

- Verified grounded responses
- Confidence scoring
- Safe fallback
- Human escalation

---

## Realtime Insights

- Compliance Gap ✅
- Missed Cross-Sell ✅
- Customer Frustration ✅

---

# Known Limitations

- Demonstration uses a compact assessment knowledge base.
- Realtime streaming is simulated for evaluation.
- Dashboard is intended for assessment demonstration.
- Local development environment metrics may differ from production.

---

# Production Improvements

- Docker Deployment
- Kubernetes Scaling
- Redis Cache
- PostgreSQL Metadata Store
- Authentication & RBAC
- Monitoring with Prometheus & Grafana
- CI/CD Pipeline
- Cloud Deployment
- Streaming Vector Search
- Automatic Knowledge Base Updates

---

# Assessment Coverage

| Module | Status |
|---------|--------|
| Question 1 – Voice Agent | ✅ Completed |
| Question 2 – Knowledge Base | ✅ Completed |
| Question 3 – Multilingual Bots | ✅ Completed |
| Question 4 – Live Insights | ✅ Completed |

---

# Security

- No secrets committed
- Environment variables supported
- PII metadata handling
- Safe fallback for unsupported queries

---

# Author

**Shruti Yadav**

AI Engineer Assessment Submission

Built using FastAPI, ChromaDB, Retrieval-Augmented Generation (RAG), Multilingual Prompt Engineering, and Realtime AI Signal Processing.