"""Module B: load style corpus from data/style/."""

from __future__ import annotations

from pathlib import Path

from .paths import STYLE_DIR, STYLE_RAW


def read_text(path: Path, limit: int | None = None) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    if limit is not None and len(text) > limit:
        return text[:limit] + "\n\n…(truncated)…"
    return text


def style_profile(limit: int = 6000) -> str:
    return read_text(STYLE_DIR / "style-profile.md", limit)


def style_summary(limit: int = 3000) -> str:
    return read_text(STYLE_DIR / "toutiao-style-summary.md", limit)


def weitoutiao_samples(limit: int = 4500) -> str:
    return read_text(STYLE_RAW / "weitoutiao-latest.txt", limit)


def article_anchor(limit: int = 3500) -> str:
    """Prefer education-style longform over template 复盘."""
    preferred = STYLE_RAW / "art_7677427031990223369.txt"  # 解套手册
    if preferred.exists():
        return read_text(preferred, limit)
    arts = sorted(STYLE_RAW.glob("art_*.txt"))
    return read_text(arts[0], limit) if arts else ""


def corpus_manifest() -> dict[str, str | bool]:
    return {
        "style_profile": (STYLE_DIR / "style-profile.md").exists(),
        "style_summary": (STYLE_DIR / "toutiao-style-summary.md").exists(),
        "weitoutiao": (STYLE_RAW / "weitoutiao-latest.txt").exists(),
        "raw_count": str(len(list(STYLE_RAW.glob("*.txt")))),
        "style_dir": str(STYLE_DIR),
    }
