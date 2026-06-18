<p align="center">
  <h1 align="center">🧠 YouTube Knowledge Engine</h1>
  <p align="center">
    <strong>Full-stack AI app that turns YouTube videos, playlists, and channels into a searchable, chat-ready knowledge base.</strong>
  </p>
  <p align="center">
    <img src="https://img.shields.io/badge/backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
    <img src="https://img.shields.io/badge/frontend-Next.js%2014-000000?style=flat-square&logo=next.js&logoColor=white" alt="Next.js">
    <img src="https://img.shields.io/badge/python-3.12-blue?style=flat-square&logo=python&logoColor=white" alt="Python">
    <img src="https://img.shields.io/badge/RAG-FAISS%20%2B%20Embeddings-orange?style=flat-square" alt="RAG">
    <img src="https://img.shields.io/badge/export-JSON%20%7C%20JSONL%20%7C%20CSV%20%7C%20Parquet-purple?style=flat-square" alt="Export">
    <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="License">
  </p>
</p>

---

## 📌 Overview

The YouTube Knowledge Engine scrapes YouTube transcripts at scale, builds a vector index over them, and lets you **chat with the content** — with answers grounded in the source transcripts and deep-linked to the exact timestamp.

It started life as a CLI scraper; this repository refactors it into a **production-ready, hostable full-stack application** with a decoupled REST API and a modern web UI, while keeping the original CLI workflow intact.

```
YouTube (video / playlist / channel)
        │  yt-dlp
        ▼
 Metadata + Transcripts  ──►  RAG Chunks  ──►  Embeddings  ──►  Vector Index (FAISS)
                                                                      │
 Natural-language question  ──►  Semantic Search  ──►  LLM answer + cited sources
```

### Runs with zero secrets by default
Out of the box the app uses a deterministic **local hashing embedder** and an **extractive answerer** — no API keys, no model downloads, works offline and in CI. Flip two env vars to upgrade to `sentence-transformers` embeddings and **Google Gemini** generative answers.

---

## 🏗️ Architecture

```
YouTube-WebScraper-RAG/
├── backend/                     # FastAPI service
│   ├── app/
│   │   ├── main.py              # App factory, CORS, lifespan
│   │   ├── config.py            # pydantic-settings (12-factor config)
│   │   ├── api/routes/          # health, index, jobs, chat, search, export
│   │   ├── schemas/             # Pydantic request/response models
│   │   └── services/
│   │       ├── youtube/         # search, metadata, transcripts, url utils
│   │       ├── rag/             # chunking, embeddings, vector store, KB, llm
│   │       ├── jobs.py          # in-memory background-job store
│   │       ├── pipeline.py      # ingest orchestration (parallel + resume)
│   │       └── export.py        # JSON / JSONL / CSV / Parquet
│   ├── youtube_scraper/         # CLI mirroring the original tool
│   ├── tests/                   # pytest suite (no network needed)
│   └── Dockerfile
├── frontend/                    # Next.js 14 + TypeScript + Tailwind
│   ├── src/app/                 # App Router pages
│   ├── src/components/          # Ingest, JobProgress, KnowledgeBaseBar, Chat
│   ├── src/lib/                 # typed API client
│   └── Dockerfile
├── docker-compose.yml           # one-command full stack
├── .github/workflows/ci.yml     # lint + types + tests + build
└── .env.example
```

### Backend modules

| Module | Role |
|--------|------|
| `services/youtube/utils.py` | URL/ID parsing for videos, shorts, playlists, channels, `@handles`; text cleaning |
| `services/youtube/search.py` | Keyless YouTube search via `yt-dlp` `ytsearch` |
| `services/youtube/metadata.py` | Video metadata + playlist/channel resolution via `yt-dlp` |
| `services/youtube/transcripts.py` | Transcript fetch (`youtube-transcript-api` → `yt-dlp`/VTT fallback), cookies support |
| `services/rag/chunking.py` | Timestamp-aware, overlapping transcript chunking |
| `services/rag/embeddings.py` | Pluggable embedders: hashing (default), sentence-transformers, Gemini |
| `services/rag/vector_store.py` | FAISS index with a NumPy brute-force fallback (cosine similarity) |
| `services/rag/knowledge_base.py` | Persistence (vectors + chunks + metadata) and retrieval |
| `services/rag/llm.py` | Pluggable answerers: extractive (default), Gemini |
| `services/pipeline.py` | Parallel workers, 429 backoff, resume-safe ingestion |

---

## 🚀 Quick Start (Docker)

The fastest way to run the whole stack:

```bash
cp .env.example .env          # optional: add GEMINI_API_KEY, set LLM_PROVIDER=gemini
docker compose up --build
```

- Frontend → http://localhost:3000
- API docs (Swagger) → http://localhost:8000/docs

---

## 🧑‍💻 Local Development

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload                          # http://localhost:8000
```

Optional higher-quality backends:

```bash
pip install -r requirements-optional.txt   # faiss-cpu, sentence-transformers, google-generativeai
```

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local            # point at your backend
npm run dev                                  # http://localhost:3000
```

---

## ⚙️ Configuration

All backend settings are environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `EMBEDDING_PROVIDER` | `hashing` | `hashing` \| `sentence-transformers` \| `gemini` |
| `EMBEDDING_DIM` | `512` | Vector size for hashing/Gemini embedders |
| `LLM_PROVIDER` | `extractive` | `extractive` \| `gemini` |
| `GEMINI_API_KEY` | — | Enables Gemini embeddings/answers |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini generative model |
| `YOUTUBE_API_KEY` | — | Optional YouTube Data API key |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `150` | Chunking parameters |
| `TOP_K` | `5` | Retrieved passages per query |
| `TRANSCRIPT_WORKERS` | `4` | Parallel transcript download threads |
| `MAX_BACKOFF` | `60` | Ceiling (s) for 429 exponential backoff |
| `COOKIES_FILE` | — | Path to `yt-dlp` `cookies.txt` for throttled/age-gated videos |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed frontend origins |

> **Enable Gemini answers:** set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=...`. Get a key at https://aistudio.google.com/app/apikey.

---

## 🔌 API

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/health` | Service + provider status |
| `POST` | `/api/search` | Preview YouTube results for a query |
| `POST` | `/api/index` | Start a background indexing job (`url` or `query`) |
| `GET` | `/api/jobs/{job_id}` | Poll job status / progress |
| `POST` | `/api/chat` | Ask a question against a knowledge base |
| `GET` | `/api/chat/{kb_id}/info` | Knowledge base stats + indexed videos |
| `GET` | `/api/export/{kb_id}?format=` | Download dataset (`json`/`jsonl`/`csv`/`parquet`) |

Example:

```bash
# Index a video
curl -X POST localhost:8000/api/index \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://youtu.be/dQw4w9WgXcQ","kb_id":"demo"}'

# Ask a question
curl -X POST localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is this video about?","kb_id":"demo"}'
```

---

## 🖥️ CLI

The original workflow lives on in `youtube_scraper`:

```bash
cd backend

# Build a knowledge base from a channel (parallel workers)
python -m youtube_scraper.main --channel "@jameshoffmann" --knowledge-base --kb-id coffee --workers 4

# Query it
python -m youtube_scraper.main --ask "How does espresso extraction work?" --kb-id coffee

# Export the indexed dataset
python -m youtube_scraper.main --kb-id coffee --format parquet --output coffee.parquet
```

Supports `--video`, `--playlist`, `--channel`, `--query`, `--ask`, `--format`, `--workers`,
`--langs`, `--delay`, `--cookies`, `--max-results`, `--top-k`, `--rag`, `--knowledge-base`.

---

## ✨ Features

1. **Multi-source ingestion** — videos, playlists, channels, `@handles`, or a search query.
2. **Smart URL handling** — accepts watch/shorts/`youtu.be` links and raw IDs.
3. **Parallel transcript fetching** with configurable workers.
4. **Rate-limit resilience** — exponential backoff on HTTP 429, capped.
5. **Resume support** — already-indexed videos are skipped; KB is checkpointed per video.
6. **Timestamp-aware RAG** — sources deep-link to the exact moment in the video.
7. **Pluggable AI** — hashing / sentence-transformers / Gemini embeddings; extractive / Gemini answers.
8. **Multi-format export** — JSON, JSONL, CSV, Parquet.
9. **Background jobs** with live progress in the UI.
10. **Production tooling** — Docker, docker-compose, CI (ruff + mypy + pytest + Next build).

---

## 🧪 Testing & Quality

```bash
# Backend
cd backend
ruff check .
mypy app youtube_scraper
pytest -q

# Frontend
cd frontend
npm run lint
npm run typecheck
npm run build
```

The backend test suite is fully hermetic (no network, no API keys) thanks to the
deterministic hashing embedder and extractive answerer.

---

## 🍪 Optional: cookies.txt

YouTube can throttle transcript downloads. Export a `cookies.txt` from a logged-in
browser session and point the backend at it via `COOKIES_FILE` (or `--cookies` on the
CLI). `cookies.txt` is gitignored — never commit it.

---

## 📄 License

MIT — see [LICENSE](LICENSE).
