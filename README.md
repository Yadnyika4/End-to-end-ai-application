# 🤖 AI Application — LangChain + Gemini/OpenAI + FastAPI + Streamlit

A production-style, end-to-end AI application that combines LLM orchestration,
a REST API backend, and a modern chat-based web UI. Chat with an AI assistant,
upload PDFs, ask questions about them, and generate summaries in multiple
styles — all with multi-turn conversation memory.

---

## 📖 Project Overview

| | |
|---|---|
| **Backend** | FastAPI (Python 3.11) |
| **Frontend** | Streamlit (dark theme) |
| **LLM Orchestration** | LangChain |
| **Default LLM** | Google Gemini (`gemini-1.5-flash`) |
| **Alternate LLM** | OpenAI (`gpt-4o-mini`), switchable via env var |
| **PDF Parsing** | PyPDF2 |
| **Memory** | LangChain `ConversationBufferWindowMemory`, per-session |

The app lets a user chat naturally with an LLM, upload a PDF and ask
questions grounded in its content, and generate short / detailed / bullet-point
summaries — all through a clean REST API consumed by a Streamlit frontend.

---

## 🏗️ Architecture

```
User
 ↓
FastAPI (routes.py)
 ↓
LangChain Prompt Template (prompts.py)
 ↓
Conversation Memory (memory.py)
 ↓
Gemini / OpenAI LLM (services.py)
 ↓
Response Formatter (models.py)
 ↓
Frontend (Streamlit)
```

A rendered diagram is included at [`architecture.png`](./architecture.png).

### Mermaid Diagram

```mermaid
flowchart TD
    A[User - Streamlit Frontend] -->|HTTP request| B[FastAPI Backend - routes.py]
    B --> C[Pydantic Validation - models.py]
    C --> D[LangChain Prompt Template - prompts.py]
    D --> E[Conversation Memory - memory.py]
    E --> F{LLM Provider}
    F -->|default| G[Google Gemini via langchain-google-genai]
    F -->|alternate| H[OpenAI via langchain-openai]
    G --> I[Response Formatter]
    H --> I[Response Formatter]
    I --> B
    B -->|JSON response| A

    subgraph PDF Workflow
        J[Upload PDF] --> K[pdf_utils.py - PyPDF2 extraction]
        K --> E
        K --> L[/summarize endpoint/]
        L --> D
    end
```

---

## ✨ Features

- 💬 **Chat with AI** — natural conversation powered by LangChain + Gemini/OpenAI
- 🧠 **Multi-turn memory** — per-session conversation buffer (windowed, configurable size)
- 📄 **PDF upload** — extract text server-side with PyPDF2
- ❓ **Ask questions about uploaded PDFs** — document-grounded Q&A
- 📝 **Summarize documents** — Short / Detailed / Bullet Points styles
- 🕘 **Chat history** — retrievable via `GET /history`
- 🧹 **Clear conversation** — reset memory without losing the uploaded document
- ⚙️ **Configurable API URL** — point the frontend at any backend instance
- ⏳ **Loading animations** — spinners + simulated typing effect
- 🛡️ **Centralized error handling** — structured JSON errors, proper HTTP codes
- 🌓 **Dark theme UI** — modern, responsive Streamlit interface
- 🚦 **Rate limiting** — per-session sliding window limiter
- 📊 **Health monitoring** — `GET /health` reports LLM provider status
- 🔌 **Pluggable LLM provider** — swap Gemini ↔ OpenAI via one env var

---

## 📁 Folder Structure

```
ai_application/
│
├── backend/
│   ├── main.py            # FastAPI app, middleware, centralized exception handlers
│   ├── routes.py          # REST API endpoints (thin controllers)
│   ├── models.py          # Pydantic request/response schemas
│   ├── prompts.py         # LangChain PromptTemplate definitions
│   ├── services.py        # LLM orchestration, rate limiter (business logic)
│   ├── pdf_utils.py        # PDF storage + text extraction (PyPDF2)
│   ├── memory.py          # Per-session conversation memory store
│   ├── config.py          # Settings (env vars), logging setup
│   ├── requirements.txt   # Python dependencies (backend + frontend)
│
├── frontend/
│   └── app.py             # Streamlit UI (dark theme, chat, sidebar, uploads)
│
├── architecture.png       # Rendered architecture diagram
├── README.md              # This file
├── .env.example           # Example environment variables
└── run.sh                 # One-command install + launch script
```

---

## 🛠️ Installation

### Prerequisites
- Python 3.11+
- A Google Gemini API key ([get one here](https://aistudio.google.com/app/apikey)) and/or an OpenAI API key

### Quick start (automated)

```bash
git clone <this-repo-url>
cd ai_application
chmod +x run.sh
./run.sh
```

The script creates a virtualenv, installs dependencies, copies `.env.example`
to `.env` (edit it to add your API key), then launches both the backend and
frontend.

### Manual setup

```bash
# 1. Create and activate a virtual environment
python3.11 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r backend/requirements.txt

# 3. Configure environment variables
cp .env.example .env
# edit .env and add GEMINI_API_KEY (or OPENAI_API_KEY + LLM_PROVIDER=openai)
```

---

## 🔑 Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `LLM_PROVIDER` | No | `gemini` | `gemini` or `openai` |
| `GEMINI_API_KEY` | If using Gemini | — | Google AI Studio API key |
| `OPENAI_API_KEY` | If using OpenAI | — | OpenAI platform API key |
| `GEMINI_MODEL` | No | `gemini-1.5-flash` | Gemini model name |
| `OPENAI_MODEL` | No | `gpt-4o-mini` | OpenAI model name |
| `API_URL` | No | `http://localhost:8000` | Backend URL used by the frontend |
| `HOST` / `PORT` | No | `0.0.0.0` / `8000` | Backend bind address |
| `UPLOAD_DIR` | No | `uploads` | Temp PDF storage directory |
| `MAX_UPLOAD_MB` | No | `20` | Max PDF upload size |
| `RATE_LIMIT_PER_MINUTE` | No | `30` | Requests/minute per session |
| `MAX_MEMORY_TURNS` | No | `10` | Conversation turns retained in memory |
| `LOG_LEVEL` | No | `INFO` | Logging verbosity |

To switch to OpenAI, set:
```
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

---

## ▶️ Running the Backend

```bash
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health check: http://localhost:8000/health

## ▶️ Running the Frontend

```bash
cd frontend
streamlit run app.py --server.port 8501
```

Open http://localhost:8501 in your browser. Use the sidebar to point at your
backend (`API_URL`), upload PDFs, choose a summary style, and chat.

---

## 📚 API Documentation

### `GET /health`
Returns backend + LLM provider health status.

**Sample response:**
```json
{
  "status": "ok",
  "llm_provider": "gemini",
  "model": "gemini-1.5-flash",
  "timestamp": "2026-07-18T10:15:00.000Z"
}
```

### `POST /chat`
Multi-turn chat with conversation memory.

**Sample request:**
```json
{
  "session_id": "abc123",
  "message": "What is LangChain used for?",
  "use_document_context": false
}
```

**Sample response:**
```json
{
  "session_id": "abc123",
  "reply": "LangChain is a framework for building applications powered by large language models, providing tools for prompt management, memory, chains, and integrations with LLM providers like Gemini and OpenAI.",
  "history": [
    {"role": "user", "content": "What is LangChain used for?", "timestamp": "2026-07-18T10:15:01Z"},
    {"role": "assistant", "content": "LangChain is a framework...", "timestamp": "2026-07-18T10:15:02Z"}
  ]
}
```

### `POST /upload`
Upload a PDF (multipart form-data, plus `session_id` query param).

```bash
curl -X POST "http://localhost:8000/upload?session_id=abc123" \
  -F "file=@document.pdf"
```

**Sample response:**
```json
{
  "session_id": "abc123",
  "filename": "document.pdf",
  "num_characters": 12480,
  "num_pages": 6,
  "message": "File uploaded and processed successfully."
}
```

### `POST /summarize`
```json
{
  "session_id": "abc123",
  "style": "bullet_points"
}
```

**Sample response:**
```json
{
  "session_id": "abc123",
  "style": "bullet_points",
  "summary": "- The report covers Q3 performance across three regions.\n- Revenue grew 12% year-over-year.\n- Supply chain delays remain the top risk."
}
```

### `POST /clear-memory`
```json
{ "session_id": "abc123" }
```
```json
{ "session_id": "abc123", "message": "Conversation memory cleared." }
```

### `GET /history?session_id=abc123`
```json
{
  "session_id": "abc123",
  "history": [
    {"role": "user", "content": "Hello!", "timestamp": "2026-07-18T10:00:00Z"},
    {"role": "assistant", "content": "Hi there! How can I help?", "timestamp": "2026-07-18T10:00:01Z"}
  ]
}
```

### Error format (all endpoints)
```json
{
  "error": "HTTPException",
  "detail": "No document found for this session. Upload a PDF first via /upload.",
  "status_code": 404
}
```

---

## 🖼️ Screenshots

> Replace these placeholders with real screenshots once the app is running.

- `docs/screenshots/chat-window.png` — main chat interface
- `docs/screenshots/pdf-upload.png` — PDF upload + processing
- `docs/screenshots/summary-styles.png` — summary style selector in action
- `docs/screenshots/swagger-docs.png` — FastAPI Swagger UI

---

## 🚀 Future Improvements

- Persist sessions/history in Redis or PostgreSQL instead of in-memory dicts
- True vector-store RAG (e.g. FAISS/Chroma) for large documents instead of full-text injection
- Streaming token-by-token responses via Server-Sent Events / WebSockets
- User authentication and per-user document libraries
- Multi-file upload and cross-document Q&A
- Dockerfile + docker-compose for one-command containerized deployment
- Unit + integration test suite (pytest) with CI pipeline
- Support for additional LLM providers (Anthropic Claude, local models via Ollama)

---

## 📦 Requirements

See [`backend/requirements.txt`](./backend/requirements.txt) for the full pinned dependency list (FastAPI, Streamlit, LangChain, langchain-google-genai, langchain-openai, PyPDF2, etc.).

---

## 📝 License

This project is provided as a reference implementation / assignment deliverable. Adapt freely for your own use.
