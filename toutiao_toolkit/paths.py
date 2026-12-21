"""Repo-relative paths for data, prompts, and exports."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
STYLE_DIR = DATA / "style"
STYLE_RAW = STYLE_DIR / "raw"
TOPICS_DIR = DATA / "topics"
DRAFTS_DIR = DATA / "drafts"
EXPORTS_DIR = DATA / "exports"
JOBS_DIR = DATA / "jobs"
PROMPTS_DIR = ROOT / "prompts"

# 创作罐头 — public deep-analysis UI (no private API)
CZGTS_DEEP_ANALYSIS = "https://www.czgts.cn/v1/aiTools/deepAnalysis"
CZGTS_OFFICIAL_TOOLS = "https://www.czgts.cn/v1/aiTools/official"


def ensure_dirs() -> None:
    for d in (TOPICS_DIR, DRAFTS_DIR, EXPORTS_DIR, JOBS_DIR, STYLE_DIR, STYLE_RAW, PROMPTS_DIR):
        d.mkdir(parents=True, exist_ok=True)
