from app.schemas.models import JobStatus
from app.services.jobs import JobStore


def test_create_and_get():
    store = JobStore()
    job = store.create(kb_id="kb1")
    assert job.status == JobStatus.PENDING
    fetched = store.get(job.job_id)
    assert fetched is not None
    assert fetched.kb_id == "kb1"


def test_update():
    store = JobStore()
    job = store.create()
    updated = store.update(
        job.job_id,
        status=JobStatus.COMPLETED,
        message="done",
        progress=1.0,
        result={"chunks_indexed": 5},
    )
    assert updated is not None
    assert updated.status == JobStatus.COMPLETED
    assert updated.progress == 1.0
    assert updated.result == {"chunks_indexed": 5}


def test_update_missing_job():
    store = JobStore()
    assert store.update("nonexistent", status=JobStatus.FAILED) is None


def test_get_missing():
    store = JobStore()
    assert store.get("nope") is None
