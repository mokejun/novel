"""End-to-end: auto topics → write → compliance → publish_ready 成品."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from .compliance import check_draft
from .draft_prep import prepare_draft, save_draft_body
from .export import CHECKLIST, export_bundle
from .generate import DraftKind, generate_draft, llm_available
from .hot_auto import refresh_today
from .hot_ingest import TopicCard, load_topics
from .paths import EXPORTS_DIR, ensure_dirs
from .review_bridge import build_czgts_bundle

FINISHED_INDEX = "finished_index.json"


def _write_publish_ready(
    *,
    draft_id: str,
    topic: TopicCard,
    kind: DraftKind,
    body: str,
    engine: str,
    export_dir: Path,
) -> Path:
    report = check_draft(body)
    lines = body.strip().splitlines()
    title = lines[0].lstrip("# ").strip() if lines else topic.title
    md = f"""---
title: {title}
topic: {topic.title}
source: {topic.source}
kind: {kind}
engine: {engine}
draft_id: {draft_id}
compliance_ok: {report.ok_to_send_external}
generated_at: {datetime.now(timezone.utc).isoformat()}
---

# {title}

{chr(10).join(lines[1:]).strip() if len(lines) > 1 else body.strip()}
"""
    path = export_dir / "publish_ready.md"
    path.write_text(md.strip() + "\n", encoding="utf-8")
    # Flat copy for UI listing
    ensure_dirs()
    flat = EXPORTS_DIR / f"publish_ready_{draft_id}.md"
    flat.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def _update_finished_index(entry: dict[str, Any]) -> Path:
    ensure_dirs()
    path = EXPORTS_DIR / FINISHED_INDEX
    items: list[dict[str, Any]] = []
    if path.exists():
        try:
            items = json.loads(path.read_text(encoding="utf-8")).get("items", [])
        except json.JSONDecodeError:
            items = []
    items = [e for e in items if e.get("draft_id") != entry["draft_id"]]
    items.insert(0, entry)
    path.write_text(
        json.dumps(
            {"updated_at": datetime.now(timezone.utc).isoformat(), "items": items[:30]},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def list_finished() -> list[dict[str, Any]]:
    path = EXPORTS_DIR / FINISHED_INDEX
    if not path.exists():
        # Fallback: scan publish_ready_*.md
        out = []
        for p in sorted(EXPORTS_DIR.glob("publish_ready_*.md"), reverse=True):
            out.append(
                {
                    "draft_id": p.stem.replace("publish_ready_", ""),
                    "path": str(p),
                    "title": p.read_text(encoding="utf-8").splitlines()[0][:80],
                }
            )
        return out
    return json.loads(path.read_text(encoding="utf-8")).get("items", [])


def read_finished(draft_id: str) -> str:
    flat = EXPORTS_DIR / f"publish_ready_{draft_id}.md"
    if flat.exists():
        return flat.read_text(encoding="utf-8")
    for item in list_finished():
        if item.get("draft_id") == draft_id and item.get("path"):
            return Path(item["path"]).read_text(encoding="utf-8")
    raise FileNotFoundError(draft_id)


def run_one(topic: TopicCard, kind: DraftKind = "weitoutiao") -> dict[str, Any]:
    out_dir = prepare_draft(topic, kind)
    draft_id = out_dir.name
    body, engine = generate_draft(topic, kind)
    save_draft_body(draft_id, body)
    report = check_draft(body)
    if not report.ok_to_send_external:
        # Should be rare after auto_revise; force one more local compose
        body, engine = generate_draft(topic, kind)
        save_draft_body(draft_id, body)
        report = check_draft(body)

    export_dir = export_bundle(draft_id)
    pub = _write_publish_ready(
        draft_id=draft_id,
        topic=topic,
        kind=kind,
        body=body,
        engine=engine,
        export_dir=export_dir,
    )
    try:
        build_czgts_bundle(draft_id, open_browser=False)
    except Exception:
        pass

    entry = {
        "draft_id": draft_id,
        "title": body.splitlines()[0] if body.strip() else topic.title,
        "topic": topic.title,
        "source": topic.source,
        "kind": kind,
        "engine": engine,
        "compliance_ok": report.ok_to_send_external,
        "publish_ready": str(pub),
        "flat_path": str(EXPORTS_DIR / f"publish_ready_{draft_id}.md"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _update_finished_index(entry)
    # checklist note
    (export_dir / "README_成品.md").write_text(
        "复制 publish_ready.md 正文到今日头条即可。"
        "本工具不自动发文。可选：打开草稿目录 czgts_handoff.md 走创作罐头。\n",
        encoding="utf-8",
    )
    return entry


def run_today(
    *,
    count: int = 3,
    kind: DraftKind = "weitoutiao",
    refresh: bool = True,
) -> dict[str, Any]:
    if refresh:
        topics = refresh_today(limit=max(12, count * 3))
    else:
        topics = load_topics()
        if not topics:
            topics = refresh_today(limit=max(12, count * 3))

    # Prefer higher finance_score
    ranked = sorted(topics, key=lambda t: t.finance_score, reverse=True)
    picked = ranked[:count]
    results = [run_one(t, kind=kind) for t in picked]
    return {
        "llm_available": llm_available(),
        "topics_count": len(topics),
        "produced": results,
        "finished_index": str(EXPORTS_DIR / FINISHED_INDEX),
    }
