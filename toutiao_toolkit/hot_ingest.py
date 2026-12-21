"""Module A: hot-topic ingest (paste/import + optional TrendRadar SQLite)."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from .paths import TOPICS_DIR, ensure_dirs

FINANCE_HINTS = re.compile(
    r"(A股|股市|股票|买股|基金|债券|美债|国债|原油|黄金|白银|央行|美联储|"
    r"降息|加息|通胀|财报|养老金|消费|以旧换新|"
    r"证监会|沪深|创业板|科创|券商|银行股|新能源|半导体|板块|"
    r"华尔街|财联社|北向|成交额|指数|仓位|散户|IPO|ST|内幕|量化|"
    r"风险资产|新能源窗口|盈利|纳指|美股|财政)",
    re.I,
)


@dataclass
class TopicCard:
    id: str
    title: str
    source: str = ""
    heat: str = ""
    url: str = ""
    notes: str = ""
    finance_score: float = 0.0
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _finance_score(title: str) -> float:
    hits = len(FINANCE_HINTS.findall(title))
    return min(1.0, 0.25 * hits) if hits else 0.0


def _topics_path(name: str = "latest") -> Path:
    ensure_dirs()
    return TOPICS_DIR / f"{name}.json"


def save_topics(topics: list[TopicCard], name: str = "latest") -> Path:
    path = _topics_path(name)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(topics),
        "topics": [t.to_dict() for t in topics],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_topics(name: str = "latest") -> list[TopicCard]:
    path = _topics_path(name)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [TopicCard(**t) for t in data.get("topics", [])]


def parse_paste(text: str, source: str = "paste") -> list[TopicCard]:
    """Parse a pasted hot list: one title per line, optional `title | source | heat`."""
    topics: list[TopicCard] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        # strip leading rank numbers: "1. xxx" / "1、xxx" / "1 xxx"
        line = re.sub(r"^\d+[\.\)、\s]+", "", line).strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"\s*\|\s*", line)]
        title = parts[0]
        src = parts[1] if len(parts) > 1 else source
        heat = parts[2] if len(parts) > 2 else ""
        topics.append(
            TopicCard(
                id=uuid4().hex[:10],
                title=title,
                source=src,
                heat=heat,
                finance_score=_finance_score(title),
            )
        )
    return topics


def import_file(path: Path, source: str | None = None) -> list[TopicCard]:
    text = path.read_text(encoding="utf-8")
    return parse_paste(text, source=source or path.name)


def import_trendradar_sqlite(
    db_path: Path,
    limit: int = 40,
    finance_only: bool = True,
) -> list[TopicCard]:
    """Best-effort read from a TrendRadar daily SQLite DB (schema may vary)."""
    if not db_path.exists():
        raise FileNotFoundError(f"TrendRadar DB not found: {db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    # Probe common table/column names used by TrendRadar forks
    tables = [
        r[0]
        for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
    ]
    candidates = [
        ("news_data", ("title", "source", "hot", "url")),
        ("news", ("title", "platform", "rank", "url")),
        ("hot_news", ("title", "source", "hotness", "url")),
    ]
    rows: list[sqlite3.Row] = []
    for table, cols in candidates:
        if table not in tables:
            continue
        info = {r[1] for r in cur.execute(f"PRAGMA table_info({table})")}
        if "title" not in info:
            continue
        source_c = next((c for c in ("source", "platform", "source_name") if c in info), None)
        heat_c = next((c for c in ("hot", "hotness", "rank", "heat") if c in info), None)
        url_c = next((c for c in ("url", "link") if c in info), None)
        select = ["title"]
        if source_c:
            select.append(source_c)
        if heat_c:
            select.append(heat_c)
        if url_c:
            select.append(url_c)
        sql = f"SELECT {', '.join(select)} FROM {table} LIMIT ?"
        try:
            rows = list(cur.execute(sql, (limit * 3,)))
            break
        except sqlite3.Error:
            continue
    conn.close()

    topics: list[TopicCard] = []
    for row in rows:
        keys = row.keys()
        title = str(row["title"] if "title" in keys else row[0])
        source = str(row["source"] if "source" in keys else row["platform"] if "platform" in keys else "trendradar")
        heat = ""
        for h in ("hot", "hotness", "rank", "heat"):
            if h in keys and row[h] is not None:
                heat = str(row[h])
                break
        url = str(row["url"]) if "url" in keys and row["url"] else ""
        score = _finance_score(title)
        if finance_only and score <= 0:
            continue
        topics.append(
            TopicCard(
                id=uuid4().hex[:10],
                title=title,
                source=source,
                heat=heat,
                url=url,
                finance_score=score,
                notes="imported from TrendRadar sqlite",
            )
        )
        if len(topics) >= limit:
            break
    return topics


def filter_finance(topics: list[TopicCard], min_score: float = 0.25) -> list[TopicCard]:
    return [t for t in topics if t.finance_score >= min_score]


def get_topic(topic_id: str, name: str = "latest") -> TopicCard | None:
    for t in load_topics(name):
        if t.id == topic_id:
            return t
    return None
