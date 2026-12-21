# Demo notes — Toutiao creator toolkit MVP

Date: 2026-12-21 (Asia/Shanghai)

## What was built

Full local loop in `mokejun/novel`:

1. **Hot topics** — paste/import + optional TrendRadar SQLite  
2. **Style draft** — Cursor context packs for **微头条** and **长文** (no external LLM key)  
3. **Review** — local compliance gate + **创作罐头** deep-link/handoff  
4. **Export** — human publish checklist (no auto-publish)

## Smoke commands (recorded in CI-less local run)

```bash
python3 -m toutiao_toolkit status
python3 -m toutiao_toolkit topics import --file data/topics/sample_paste.txt
python3 -m toutiao_toolkit topics list
# pick an id from the list, e.g.:
python3 -m toutiao_toolkit draft prepare --topic <ID> --type weitoutiao
python3 -m toutiao_toolkit review check --draft <DRAFT_ID>
python3 -m toutiao_toolkit review czgts --draft <DRAFT_ID>
python3 -m toutiao_toolkit export --draft <DRAFT_ID>
```

Cursor generation step: open `data/drafts/<id>/context_for_cursor.md` in Agent, overwrite `draft.md`, then re-run `review check`.

## 创作罐头对接

- UI: https://www.czgts.cn/v1/aiTools/deepAnalysis  
- Workflow: local `review check` → `review czgts` writes `czgts_handoff.md` → you log in (if needed) and paste a **published** article URL or mobile author URL.  
- **Blocker:** no documented public REST API found; login/cookie stays in your browser. Unpublished drafts are reviewed locally first.

## Compliance stance

Confirmed **no** 头条财经专业资质 (2026-12-21). Hard-blocks stock-picking / return-promise / follow-trade phrasing; strips them in preview; warns on missing risk hints and clickbait. 创作罐头 = browser deep-link/handoff (user login OK).
