"""Dump chunks to disk in whatever format someone wants them in. Parquet is
mostly there for people who want to load this straight into pandas/polars
for fine-tuning data prep.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Literal

ExportFormat = Literal["json", "jsonl", "csv", "parquet"]

_FIELDS = ["video_id", "title", "url", "start", "end", "text"]


def export_chunks(
    chunks: list[dict],
    out_path: Path,
    fmt: ExportFormat,
) -> Path:
    """Write ``chunks`` to ``out_path`` in the requested format. Returns the path."""

    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {field: chunk.get(field) for field in _FIELDS}
        for chunk in chunks
    ]

    if fmt == "json":
        out_path.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    elif fmt == "jsonl":
        with out_path.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    elif fmt == "csv":
        with out_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    elif fmt == "parquet":
        import pandas as pd

        pd.DataFrame(rows, columns=_FIELDS).to_parquet(out_path, index=False)
    else:  # pragma: no cover - guarded by Literal typing
        raise ValueError(f"Unsupported export format: {fmt}")

    return out_path


def export_extension(fmt: ExportFormat) -> str:
    return {"json": "json", "jsonl": "jsonl", "csv": "csv", "parquet": "parquet"}[fmt]
