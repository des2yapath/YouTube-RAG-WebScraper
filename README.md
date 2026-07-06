# YouTube RAG WebScraper

Scrapes transcripts off YouTube videos (or whole playlists/channels), chunks and
embeds them, and lets you chat with the content — answers come with citations
back to the source video and timestamp, not just a vague summary.

Started out as a plain CLI scraper I used for pulling transcripts off a few
channels. Turned it into a proper FastAPI + Next.js app so I could actually
use it from a browser instead of remembering argparse flags. The old CLI still
works too, it's just not the main way in anymore.

```
video/playlist/channel url  ─┐
                              ├─► yt-dlp / transcript-api ─► chunk ─► embed ─► vector index
search query                ─┘

question ─► embed ─► similarity search ─► top chunks ─► answer (extractive or Gemini)
```

## Why it works with zero API keys

Default setup uses a deterministic hashing-based embedder and a "just show me
the relevant passages" extractive answerer. No model downloads, no keys, works
fine offline or in CI. It's not going to give you GPT-quality answers — it's
closer to smart full-text search with citations — but it proves the whole
pipeline end to end without asking for anything. Flip `LLM_PROVIDER=gemini`
(and set `GEMINI_API_KEY`) once you want actual generated answers instead of
stitched-together excerpts.

## Layout

```
backend/
  app/
    main.py              # FastAPI app + CORS + startup logging
    config.py             # env-var based settings
    api/routes/           # health, index, jobs, chat, search, export
    schemas/models.py     # request/response pydantic models
    services/
      youtube/            # yt-dlp wrappers: search, metadata, transcripts, url parsing
      rag/                # chunking, embeddings, vector store, knowledge base, llm
      pipeline.py          # the actual ingest worker (parallel + resumable)
      jobs.py              # in-memory job tracking (see note below)
      export.py            # json/jsonl/csv/parquet dump
  youtube_scraper/         # the original CLI, still works standalone
  tests/                   # pytest, all offline/mocked
  Dockerfile
frontend/
  src/app/                 # Next.js app router
  src/components/          # IngestPanel, JobProgress, KnowledgeBaseBar, ChatPanel
  src/lib/                 # api client + types
  Dockerfile
docker-compose.yml
.github/workflows/ci.yml
```

## Running it

Fastest path is docker compose:

```bash
cp .env.example .env
docker compose up --build
```

Frontend at http://localhost:3000, API + swagger docs at http://localhost:8000/docs.

### Running it without docker

Backend:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Optional deps if you want the better embedder/vector search instead of the
default hashing + brute-force numpy setup:

```bash
pip install -r requirements-optional.txt   # faiss-cpu, sentence-transformers, google-generativeai
```

## Config

Everything's an env var, see `.env.example` for the full list. The ones you'll
actually care about:

- `EMBEDDING_PROVIDER` — `hashing` (default) / `sentence-transformers` / `gemini`
- `LLM_PROVIDER` — `extractive` (default) / `gemini`
- `GEMINI_API_KEY` — needed for either gemini option above
- `CHUNK_SIZE` / `CHUNK_OVERLAP` — 900/150 chars by default, tweak if your
  transcripts are especially dense or sparse
- `TRANSCRIPT_WORKERS` — how many videos to fetch in parallel (default 4)
- `COOKIES_FILE` — point this at a `cookies.txt` if YouTube starts throttling you

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/api/health` | is it alive, what providers are configured |
| POST | `/api/search` | preview matching videos before you commit to indexing them |
| POST | `/api/index` | kick off a background ingest job (`url` or `query`) |
| GET | `/api/jobs/{job_id}` | poll for progress |
| POST | `/api/chat` | ask a question against an indexed kb |
| GET | `/api/chat/{kb_id}/info` | stats + video list for a kb |
| GET | `/api/export/{kb_id}?format=` | download as json/jsonl/csv/parquet |

```bash
curl -X POST localhost:8000/api/index \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://youtu.be/dQw4w9WgXcQ","kb_id":"demo"}'

curl -X POST localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is this video about?","kb_id":"demo"}'
```

## CLI

```bash
cd backend
python -m youtube_scraper.main --channel "@some_channel" --knowledge-base --kb-id my-kb --workers 4
python -m youtube_scraper.main --ask "some question" --kb-id my-kb
python -m youtube_scraper.main --kb-id my-kb --format parquet --output out.parquet
```

## Testing

```bash
cd backend && ruff check . && mypy app youtube_scraper && pytest -q
cd frontend && npm run lint && npm run typecheck && npm run build
```

Backend tests don't touch the network — everything's mocked, so it works in CI
without secrets.

## Known limitations / stuff I'd fix given more time

- Job tracking is an in-memory dict (see `services/jobs.py`). Fine for one
  instance, but jobs vanish on restart and won't be visible across replicas if
  this ever needs to scale horizontally. Would swap for Redis/RQ at that point.
- No streaming responses on chat yet — it waits for the full answer before
  showing anything. Would need SSE on both ends, haven't gotten to it.
- The hashing embedder is genuinely just decent full-text search, not real
  semantic search. Turn on sentence-transformers or Gemini if that matters
  for what you're doing with it.
- `cookies.txt` support exists for throttled/age-restricted videos but I
  haven't stress-tested it against heavy throttling — use at your own risk,
  and don't commit the file (it's gitignored already).

## License

MIT, see [LICENSE](LICENSE).
