from app.config import Settings
from app.schemas.models import JobStatus, VideoMetadata
from app.services import pipeline
from app.services.jobs import JobStore
from app.services.youtube.transcripts import TranscriptSegment


def _fake_metadata(video_id: str) -> VideoMetadata:
    return VideoMetadata(
        video_id=video_id,
        title=f"Video {video_id}",
        url=f"https://www.youtube.com/watch?v={video_id}",
        channel="Chan",
    )


def _fake_transcript(video_id, languages=None, cookies_file=None):
    return [
        TranscriptSegment(text=f"segment {i} about retrieval augmented generation", start=i * 5.0, duration=5.0)
        for i in range(20)
    ]


def test_run_ingest_url(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "resolve_video_ids", lambda url, max_results: ["aaaaaaaaaaa", "bbbbbbbbbbb"])
    monkeypatch.setattr(pipeline, "get_video_metadata", _fake_metadata)
    monkeypatch.setattr(pipeline, "fetch_transcript", _fake_transcript)

    settings = Settings(data_dir=tmp_path / "data", embedding_dim=128, environment="test")
    store = JobStore()
    job = store.create()

    result = pipeline.run_ingest(
        job_id=job.job_id,
        kb_id="kb-pipeline",
        url="https://www.youtube.com/playlist?list=PL",
        query=None,
        max_results=5,
        settings=settings,
        store=store,
    )

    assert result["videos_indexed"] == 2
    assert result["chunks_indexed"] > 0
    assert store.get(job.job_id).status == JobStatus.COMPLETED


def test_run_ingest_query(monkeypatch, tmp_path):
    monkeypatch.setattr(
        pipeline,
        "search_videos",
        lambda query, max_results: [_fake_metadata("ccccccccccc")],
    )
    monkeypatch.setattr(pipeline, "get_video_metadata", _fake_metadata)
    monkeypatch.setattr(pipeline, "fetch_transcript", _fake_transcript)

    settings = Settings(data_dir=tmp_path / "data", embedding_dim=128, environment="test")
    store = JobStore()
    job = store.create()

    result = pipeline.run_ingest(
        job_id=job.job_id,
        kb_id="kb-query",
        url=None,
        query="rag tutorial",
        max_results=5,
        settings=settings,
        store=store,
    )
    assert result["videos_indexed"] == 1


def test_run_ingest_safe_records_failure(monkeypatch, tmp_path):
    def boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(pipeline, "_resolve_video_ids", boom)
    settings = Settings(data_dir=tmp_path / "data", embedding_dim=128, environment="test")
    store = JobStore()
    job = store.create()

    pipeline.run_ingest_safe(
        job_id=job.job_id,
        kb_id="kb-fail",
        url="https://youtu.be/aaaaaaaaaaa",
        query=None,
        max_results=5,
        settings=settings,
        store=store,
    )
    assert store.get(job.job_id).status == JobStatus.FAILED


def test_run_ingest_resume_skips_existing(monkeypatch, tmp_path):
    calls = {"n": 0}

    def counting_transcript(video_id, languages=None, cookies_file=None):
        calls["n"] += 1
        return _fake_transcript(video_id)

    monkeypatch.setattr(
        pipeline, "resolve_video_ids", lambda url, max_results: ["aaaaaaaaaaa"]
    )
    monkeypatch.setattr(pipeline, "get_video_metadata", _fake_metadata)
    monkeypatch.setattr(pipeline, "fetch_transcript", counting_transcript)

    settings = Settings(data_dir=tmp_path / "data", embedding_dim=128, environment="test")
    store = JobStore()

    first = store.create()
    pipeline.run_ingest(
        job_id=first.job_id, kb_id="kb-resume", url="https://youtu.be/aaaaaaaaaaa",
        query=None, max_results=5, settings=settings, store=store,
    )
    assert calls["n"] == 1

    # Re-running should skip the already-indexed video (no new fetch).
    second = store.create()
    result = pipeline.run_ingest(
        job_id=second.job_id, kb_id="kb-resume", url="https://youtu.be/aaaaaaaaaaa",
        query=None, max_results=5, settings=settings, store=store,
    )
    assert calls["n"] == 1
    assert result["videos_indexed"] == 0
    assert result["already_indexed"] == 1


def test_slugify():
    assert pipeline.slugify("Hello, World!") == "hello-world"
