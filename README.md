# Darwix AI — AI Engineer Assessment

Assessment submission: a FastAPI voice-agent and retrieval demo built for the Darwix AI Engineer assessment. It covers four assessment questions — a knowledge-grounded voice agent, a knowledge-base engine, multilingual voice bots, and realtime call insights — with a small HTML dashboard.

## Status

**Assessment submission, not a production system.** The "enterprise-grade / production-ready" wording in earlier versions of this README overstated it. There is no authentication, no deployment, and no CI. The retrieval is grounded in a small local knowledge base; results are only as good as that data.

## What It Does

| Module | Contents |
|--------|----------|
| Q1 — Knowledge-grounded voice agent | FastAPI webhook server (`q1_voice_agent/webhook_server.py`): grounded responses, confidence scoring, human escalation, out-of-scope detection, safe fallbacks |
| Q2 — Knowledge base | ChromaDB vector store with metadata indexing, chunking, duplicate removal, semantic retrieval (`q2_knowledge_base/kb_engine.py`, `test_retrieval.py`) |
| Q3 — Multilingual voice bots | Prompt packs for Philippines (Taglish) and Indonesia (Bahasa Indonesia) voice flows (`q3_multilingual_bots/`) |
| Q4 — Realtime insights | WebSocket nudge server and a call simulator (`q4_realtime_nudges/`) |

## Tech Stack

- Python, FastAPI, Uvicorn, WebSockets
- ChromaDB (local vector store), local embeddings
- Deepgram Nova-2 (voice, via webhook API)
- HTML / CSS / JavaScript dashboard (`dashboard.html`)
- pytest (`q2_knowledge_base/test_retrieval.py`)

## Project Structure

```text
├── q1_voice_agent/        # webhook_server.py
├── q2_knowledge_base/     # kb_engine.py, test_retrieval.py
├── q3_multilingual_bots/  # prompts_ph.py, prompts_id.py
├── q4_realtime_nudges/   # live_nudges_server.py, simulate_call.py
├── dashboard.html
├── config.py
├── requirements.txt
└── README.md
```

## How to Run

```bash
pip install -r requirements.txt
cp .env.example .env   # add your API keys; never commit real keys
uvicorn q1_voice_agent.webhook_server:app --reload
```

Run the knowledge-base tests:

```bash
pytest q2_knowledge_base/test_retrieval.py
```

Open `dashboard.html` in a browser for the dashboard views.

## Known Limitations

- No authentication or role-based access.
- Kubernetes, Redis, PostgreSQL, and Prometheus/Grafana are **not implemented** — they were listed earlier as future production improvements only.
- The committed `chroma_db/` directory and `__pycache__/` files are local artefacts, not part of the deliverable.

## Author

**Shruti Yadav** — B.Tech ECE, IIIT Kota (2027)
