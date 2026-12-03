"""Course-output helpers; never overwrite an existing lesson directory."""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
from ashare_data.config import DATA_VERSION, DATABASE_PATH, PROJECT_ROOT

BASE = PROJECT_ROOT / "runs" / "sqlite_lessons"


def prepare_lesson_output(lesson: str) -> Path:
    path = BASE / lesson
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_provenance(output_dir: Path, *, lesson: str, research_dates, fields,
                     missing_counts: dict, result_files: list[str], extra: dict | None = None):
    meta = {
        "lesson": lesson,
        "data_source": "SQLite",
        "database_path": str(DATABASE_PATH),
        "official_data_version": DATA_VERSION,
        "research_dates": [str(pd.Timestamp(x).date()) for x in research_dates if x is not None],
        "fields_used": list(fields),
        "missing_counts": missing_counts,
        "result_files": result_files,
        "scope_note": "教学数据和理论计算结果，不表示历史真实可成交。",
    }
    if extra:
        meta.update(extra)
    (output_dir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
