"""Cursor-native write path: queue + produce 成品 without pasting Cursor tokens."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .generate import DraftKind, write_backend
from .paths import JOBS_DIR, ensure_dirs
from .pipeline import run_today

PENDING = "cursor_write_pending.json"
LATEST = "cursor_write_latest.json"


def queue_cursor_write(
    *,
    count: int = 3,
    kind: DraftKind = "weitoutiao",
    note: str = "",
) -> Path:
    """Leave a job file Cloud Agent can pick up; does not require any Cursor token."""
    ensure_dirs()
    payload = {
        "queued_at": datetime.now(timezone.utc).isoformat(),
        "count": count,
        "kind": kind,
        "note": note
        or (
            "请 Cloud Agent 执行: python3 -m toutiao_toolkit pipeline run "
            f"--count {count} --type {kind} ；可将成品润色后写回 data/exports/。"
        ),
        "command": f"python3 -m toutiao_toolkit pipeline run --count {count} --type {kind}",
        "do_not": "不要粘贴 Cursor session / API token 到本应用或环境变量。",
        "backend": write_backend(),
    }
    path = JOBS_DIR / PENDING
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run_cursor_native(
    *,
    count: int = 3,
    kind: DraftKind = "weitoutiao",
    refresh: bool = True,
) -> dict[str, Any]:
    """
    Produce publish-ready drafts without external LLM keys.

    Uses the in-process style composer (same as pipeline default when no key).
    Also writes a job receipt so a Cloud Agent turn can refine later.
    """
    job = queue_cursor_write(count=count, kind=kind)
    result = run_today(count=count, kind=kind, refresh=refresh)
    # Tag engines as cursor_native when local
    for item in result.get("produced") or []:
        if item.get("engine") in ("local", "local_style", None):
            item["engine"] = "cursor_native"
    receipt = {
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "job": json.loads(job.read_text(encoding="utf-8")),
        "result": result,
        "backend": write_backend(),
    }
    ensure_dirs()
    latest = JOBS_DIR / LATEST
    latest.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    # Clear pending once run locally
    if job.exists():
        job.unlink()
    result["cursor_native"] = True
    result["receipt"] = str(latest)
    result["write_backend"] = write_backend()
    return result


def pending_job() -> dict[str, Any] | None:
    path = JOBS_DIR / PENDING
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
