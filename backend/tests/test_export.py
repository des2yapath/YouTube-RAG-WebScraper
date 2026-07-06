import csv
import json

from app.services.export import export_chunks

CHUNKS = [
    {
        "video_id": "aaaaaaaaaaa",
        "title": "Video A",
        "url": "https://youtu.be/aaaaaaaaaaa",
        "start": 0.0,
        "end": 5.0,
        "text": "hello world",
    },
    {
        "video_id": "bbbbbbbbbbb",
        "title": "Video B",
        "url": "https://youtu.be/bbbbbbbbbbb",
        "start": 5.0,
        "end": 10.0,
        "text": "second chunk",
    },
]


def test_export_json(tmp_path):
    out = export_chunks(CHUNKS, tmp_path / "out.json", "json")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data) == 2
    assert data[0]["video_id"] == "aaaaaaaaaaa"


def test_export_jsonl(tmp_path):
    out = export_chunks(CHUNKS, tmp_path / "out.jsonl", "jsonl")
    lines = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(lines) == 2


def test_export_csv(tmp_path):
    out = export_chunks(CHUNKS, tmp_path / "out.csv", "csv")
    with out.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    assert rows[1]["text"] == "second chunk"


def test_export_parquet(tmp_path):
    import pandas as pd

    out = export_chunks(CHUNKS, tmp_path / "out.parquet", "parquet")
    df = pd.read_parquet(out)
    assert list(df["video_id"]) == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
