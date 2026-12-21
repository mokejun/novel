"""Auto-fetch finance hot topics from public NewsNow-style feeds (TrendRadar-compatible ids)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from uuid import uuid4

from .hot_ingest import TopicCard, _finance_score, filter_finance, save_topics

# Same platform ids TrendRadar commonly uses via NewsNow aggregators.
DEFAULT_SOURCES = (
    "wallstreetcn-hot",
    "cls-hot",
    "toutiao",
    "weibo",
)

NEWSNOW_BASES = (
    "https://newsnow.busiyi.world/api/s?id={id}",
    "https://newsnow.im/api/s?id={id}",
)

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _get_json(url: str, timeout: int = 20) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None


def fetch_source(source_id: str) -> list[TopicCard]:
    topics: list[TopicCard] = []
    for base in NEWSNOW_BASES:
        data = _get_json(base.format(id=source_id))
        if not data or not isinstance(data.get("items"), list):
            continue
        for item in data["items"]:
            title = str(item.get("title") or "").strip()
            if not title:
                continue
            url = str(item.get("url") or item.get("mobileUrl") or "")
            heat = ""
            for k in ("extra", "hot", "rank"):
                v = item.get(k)
                if v is not None and not isinstance(v, (dict, list)):
                    heat = str(v)
                    break
            topics.append(
                TopicCard(
                    id=uuid4().hex[:10],
                    title=title,
                    source=source_id,
                    heat=heat,
                    url=url,
                    finance_score=_finance_score(title),
                    notes="auto-fetched",
                )
            )
        if topics:
            break
    return topics


def refresh_today(
    *,
    sources: tuple[str, ...] = DEFAULT_SOURCES,
    limit: int = 12,
    finance_only: bool = True,
    name: str = "latest",
) -> list[TopicCard]:
    """Pull hotspots, prefer finance, dedupe by title, save as today's list."""
    seen: set[str] = set()
    merged: list[TopicCard] = []
    for sid in sources:
        for t in fetch_source(sid):
            key = t.title.strip()
            if key in seen:
                continue
            seen.add(key)
            merged.append(t)

    # Rank: finance_score desc, keep source diversity lightly
    merged.sort(key=lambda t: (t.finance_score, bool(t.url)), reverse=True)
    if finance_only:
        fin = filter_finance(merged, min_score=0.25)
        # If filter too aggressive, keep top mixed but finance-first
        chosen = fin[:limit] if len(fin) >= max(3, limit // 2) else merged[:limit]
    else:
        chosen = merged[:limit]

    # Re-id for stability in UI after save
    for i, t in enumerate(chosen):
        t.id = f"t{i+1:02d}{uuid4().hex[:6]}"
    save_topics(chosen, name=name)
    return chosen
