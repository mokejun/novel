"""Prepare Cursor Agent context packs for style-faithful drafting (no external LLM)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .hot_ingest import TopicCard
from .paths import DRAFTS_DIR, PROMPTS_DIR, ensure_dirs
from . import style_corpus

DraftKind = Literal["weitoutiao", "article"]


def _load_prompt(kind: DraftKind) -> str:
    name = "draft_weitoutiao.md" if kind == "weitoutiao" else "draft_article.md"
    path = PROMPTS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing prompt pack: {path}")
    return path.read_text(encoding="utf-8")


def build_context_pack(topic: TopicCard, kind: DraftKind) -> str:
    prompt = _load_prompt(kind)
    profile = style_corpus.style_profile()
    summary = style_corpus.style_summary()
    if kind == "weitoutiao":
        samples = style_corpus.weitoutiao_samples()
        sample_label = "微头条样本"
    else:
        samples = (
            style_corpus.weitoutiao_samples(2500)
            + "\n\n---\n\n"
            + style_corpus.article_anchor()
        )
        sample_label = "微头条锚点 + 教育长文样本"

    return f"""# Cursor Agent 写稿任务包
生成时间: {datetime.now(timezone.utc).isoformat()}
体裁: {kind}
说明: 本文件供你在 Cursor Agent 中打开并执行。无需外部 API Key。
写完后把成稿保存到同目录的 `draft.md`（或让 CLI `draft save` 收录）。

## 选题
- id: {topic.id}
- title: {topic.title}
- source: {topic.source}
- heat: {topic.heat}
- url: {topic.url}
- notes: {topic.notes}

## 系统提示词（prompt pack）
{prompt}

## 风格摘要
{summary}

## 风格档案（节选）
{profile}

## {sample_label}
{samples}

## 你的输出要求
1. 只输出可发布正文（可含标题行），不要解释过程。
2. 合规（账号已确认无财经专业资质）：硬禁止荐股/买卖指令/收益承诺/跟仓话术；文末风险提示。
3. 语气对齐「大宝的股事」微头条真声；去 AI 味 = 具体细节与节奏，不是躲检测。
"""


def prepare_draft(topic: TopicCard, kind: DraftKind) -> Path:
    ensure_dirs()
    draft_id = f"{kind}_{topic.id}_{uuid4().hex[:6]}"
    out_dir = DRAFTS_DIR / draft_id
    out_dir.mkdir(parents=True, exist_ok=True)
    pack = build_context_pack(topic, kind)
    (out_dir / "context_for_cursor.md").write_text(pack, encoding="utf-8")
    meta = {
        "draft_id": draft_id,
        "kind": kind,
        "topic": topic.to_dict(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "awaiting_cursor_generation",
        "instructions": (
            "Open context_for_cursor.md in Cursor Agent, generate the draft, "
            "save body to draft.md in this folder, then run: "
            f"python -m toutiao_toolkit review check --draft {draft_id}"
        ),
    }
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # skeleton so the folder is usable before generation
    skeleton = _skeleton(topic, kind)
    (out_dir / "draft.md").write_text(skeleton, encoding="utf-8")
    (out_dir / "README.md").write_text(
        f"""# Draft `{draft_id}`

1. 在 Cursor 中打开 `context_for_cursor.md`，让 Agent 按提示生成成稿。
2. 用生成结果覆盖 `draft.md`（保留风险提示）。
3. 运行本地合规：`python -m toutiao_toolkit review check --draft {draft_id}`
4. 通过后走创作罐头桥：`python -m toutiao_toolkit review czgts --draft {draft_id}`
5. 导出发布清单：`python -m toutiao_toolkit export --draft {draft_id}`
""",
        encoding="utf-8",
    )
    return out_dir


def _skeleton(topic: TopicCard, kind: DraftKind) -> str:
    if kind == "weitoutiao":
        return f"""（待 Cursor 生成 — 微头条）

{topic.title}

【在此写 200–400 字盘感。保留口语与反共识，勿荐股。】

风险提示：以上内容仅为个人经验分享，不构成任何投资建议。股市有风险，入市需谨慎。
#今日复盘# #今日A股# #股市分析# #股市点评# #A股#
"""
    return f"""（待 Cursor 生成 — 长文）

标题：围绕「{topic.title}」写教育/评论向长文

一、钩子
二、分析
三、散户可执行原则（仓位/心态，不点名买卖个股）
四、互动提问

风险提示：以上内容仅为个人经验分享，不构成任何投资建议。股市有风险，入市需谨慎。
#今日复盘# #今日A股# #股市分析# #股市点评# #A股#
"""


def draft_dir(draft_id: str) -> Path:
    path = DRAFTS_DIR / draft_id
    if not path.exists():
        raise FileNotFoundError(f"Draft not found: {draft_id}")
    return path


def read_draft_body(draft_id: str) -> str:
    path = draft_dir(draft_id) / "draft.md"
    return path.read_text(encoding="utf-8")


def save_draft_body(draft_id: str, text: str) -> Path:
    path = draft_dir(draft_id) / "draft.md"
    path.write_text(text, encoding="utf-8")
    meta_path = draft_dir(draft_id) / "meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["status"] = "draft_saved"
        meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def list_drafts() -> list[str]:
    ensure_dirs()
    return sorted(p.name for p in DRAFTS_DIR.iterdir() if p.is_dir())
