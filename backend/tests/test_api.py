from app.schemas.models import VideoMetadata
from app.services import pipeline
from app.services.youtube.transcripts import TranscriptSegment


def test_root(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["health"] == "/api/health"


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["embedding_provider"] == "hashing"
    assert body["llm_provider"] == "extractive"


def test_ingest_requires_input(client):
    resp = client.post("/api/index", json={})
    assert resp.status_code == 422


def test_ingest_then_job_then_chat(client, monkeypatch):
    monkeypatch.setattr(
        pipeline, "resolve_video_ids", lambda url, max_results: ["aaaaaaaaaaa"]
    )
    monkeypatch.setattr(
        pipeline,
        "get_video_metadata",
        lambda vid: VideoMetadata(
            video_id=vid,
            title="RAG Explained",
            url=f"https://www.youtube.com/watch?v={vid}",
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "fetch_transcript",
        lambda vid, languages=None, cookies_file=None: [
            TranscriptSegment(
                text="retrieval augmented generation combines search with language models",
                start=float(i * 5),
                duration=5.0,
            )
            for i in range(15)
        ],
    )

    resp = client.post(
        "/api/index",
        json={"url": "https://youtu.be/aaaaaaaaaaa", "kb_id": "api-test-kb"},
    )
    assert resp.status_code == 202
    body = resp.json()
    job_id = body["job_id"]
    assert body["kb_id"] == "api-test-kb"

    # Background task has run by the time the response returns in TestClient.
    job_resp = client.get(f"/api/jobs/{job_id}")
    assert job_resp.status_code == 200
    assert job_resp.json()["status"] == "completed"

    info = client.get("/api/chat/api-test-kb/info")
    assert info.status_code == 200
    assert info.json()["video_count"] == 1

    chat = client.post(
        "/api/chat",
        json={"question": "what is retrieval augmented generation?", "kb_id": "api-test-kb"},
    )
    assert chat.status_code == 200
    chat_body = chat.json()
    assert chat_body["sources"]
    assert chat_body["provider"] == "extractive"

    export = client.get("/api/export/api-test-kb", params={"format": "jsonl"})
    assert export.status_code == 200
    assert export.text.strip()


def test_chat_missing_kb(client):
    resp = client.post(
        "/api/chat", json={"question": "hi", "kb_id": "does-not-exist"}
    )
    assert resp.status_code == 404


def test_job_not_found(client):
    assert client.get("/api/jobs/nope").status_code == 404


def test_kb_id_rejects_path_traversal(client):
    # POST bodies are not URL-normalized, so the model must reject traversal.
    chat = client.post(
        "/api/chat", json={"question": "hi", "kb_id": "../../etc/passwd"}
    )
    assert chat.status_code == 422

    index = client.post(
        "/api/index", json={"url": "https://youtu.be/aaaaaaaaaaa", "kb_id": "../evil"}
    )
    assert index.status_code == 422

    # The export path param must reject ids containing "." (needed for traversal).
    export = client.get("/api/export/foo..bar")
    assert export.status_code == 422
