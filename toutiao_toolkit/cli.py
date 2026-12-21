"""CLI entry: topics → draft prep → review → export."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .draft_prep import list_drafts, prepare_draft, save_draft_body
from .export import export_bundle
from .agent_write import run_cursor_native
from .generate import llm_available, write_backend
from .hot_auto import refresh_today
from .hot_ingest import (
    filter_finance,
    get_topic,
    import_file,
    import_trendradar_sqlite,
    load_topics,
    parse_paste,
    save_topics,
)
from .paths import ROOT, TOPICS_DIR, ensure_dirs
from .pipeline import list_finished, run_today
from .review_bridge import build_czgts_bundle, format_report_text, run_local_check
from .style_corpus import corpus_manifest


def _cmd_topics_import(args: argparse.Namespace) -> int:
    if args.file:
        topics = import_file(Path(args.file), source=args.source or Path(args.file).name)
    elif args.trendradar_db:
        topics = import_trendradar_sqlite(
            Path(args.trendradar_db),
            limit=args.limit,
            finance_only=not args.all_topics,
        )
    elif args.paste_file:
        text = Path(args.paste_file).read_text(encoding="utf-8")
        topics = parse_paste(text, source=args.source or "paste")
    else:
        print("Paste lines (title [| source [| heat]]), end with Ctrl-D / Ctrl-Z:", file=sys.stderr)
        text = sys.stdin.read()
        topics = parse_paste(text, source=args.source or "paste")

    if not args.all_topics:
        filtered = filter_finance(topics)
        topics = filtered or topics  # fall back if filter empties
    path = save_topics(topics, name=args.name)
    print(f"Saved {len(topics)} topics → {path}")
    for t in topics[:15]:
        print(f"  {t.id}\t{t.finance_score:.2f}\t{t.title[:60]}")
    if len(topics) > 15:
        print(f"  … +{len(topics) - 15} more")
    return 0


def _cmd_topics_list(args: argparse.Namespace) -> int:
    topics = load_topics(args.name)
    if not topics:
        print(f"No topics in {TOPICS_DIR / (args.name + '.json')}. Run: topics import")
        return 1
    for t in topics:
        print(f"{t.id}\t{t.finance_score:.2f}\t[{t.source}]\t{t.title}")
    return 0


def _cmd_draft_prepare(args: argparse.Namespace) -> int:
    topic = get_topic(args.topic, name=args.topics)
    if not topic:
        print(f"Topic not found: {args.topic}", file=sys.stderr)
        return 1
    out = prepare_draft(topic, args.type)
    print(f"Draft workspace: {out}")
    print(f"Open in Cursor: {out / 'context_for_cursor.md'}")
    return 0


def _cmd_draft_list(_: argparse.Namespace) -> int:
    drafts = list_drafts()
    if not drafts:
        print("No drafts yet.")
        return 0
    for d in drafts:
        print(d)
    return 0


def _cmd_draft_save(args: argparse.Namespace) -> int:
    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    path = save_draft_body(args.draft, text)
    print(f"Saved body → {path}")
    return 0


def _cmd_review_check(args: argparse.Namespace) -> int:
    report, path = run_local_check(args.draft)
    print(format_report_text(report))
    print(f"\nWrote {path}")
    return 0 if report.ok_to_send_external else 2


def _cmd_review_czgts(args: argparse.Namespace) -> int:
    report, _ = run_local_check(args.draft)
    if not report.ok_to_send_external and not args.force:
        print("Local compliance has block-level findings. Fix draft or pass --force.", file=sys.stderr)
        print(format_report_text(report), file=sys.stderr)
        return 2
    out = build_czgts_bundle(
        args.draft,
        article_url=args.article_url or "",
        author_url=args.author_url or "",
        open_browser=args.open,
    )
    print(f"创作罐头 handoff → {out}")
    print("Login to czgts in your own browser if prompted; this tool stores no cookies.")
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    out = export_bundle(args.draft)
    print(f"Export bundle → {out}")
    print(f"Checklist → {out / 'PUBLISH_CHECKLIST.md'}")
    return 0


def _cmd_status(_: argparse.Namespace) -> int:
    ensure_dirs()
    print(f"toutiao_toolkit {__version__}")
    print(f"root: {ROOT}")
    print("style corpus:", json.dumps(corpus_manifest(), ensure_ascii=False))
    print(f"topics: {len(load_topics())}")
    print(f"drafts: {len(list_drafts())}")
    print(f"finished: {len(list_finished())}")
    print(f"llm_available: {llm_available()}")
    print(f"write_backend: {json.dumps(write_backend(), ensure_ascii=False)}")
    return 0


def _cmd_topics_refresh(args: argparse.Namespace) -> int:
    topics = refresh_today(limit=args.limit, finance_only=not args.all_topics, name=args.name)
    print(f"Auto-fetched {len(topics)} topics → {TOPICS_DIR / (args.name + '.json')}")
    for t in topics:
        print(f"  {t.id}\t{t.finance_score:.2f}\t[{t.source}]\t{t.title[:70]}")
    return 0


def _cmd_pipeline_run(args: argparse.Namespace) -> int:
    if getattr(args, "cursor_native", False):
        result = run_cursor_native(
            count=args.count, kind=args.type, refresh=not args.no_refresh
        )
    else:
        result = run_today(count=args.count, kind=args.type, refresh=not args.no_refresh)
        result["write_backend"] = write_backend()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    """Optional minimal local web UI."""
    try:
        from .webapp import run_server
    except ImportError as e:
        print(f"Web UI unavailable: {e}", file=sys.stderr)
        return 1
    run_server(host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="toutiao_toolkit",
        description="今日头条财经创作者工具箱：自动热点 → 自动成稿 → 合规 → 可复制成品",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    st = sub.add_parser("status", help="Show corpus / topics / drafts status")
    st.set_defaults(func=_cmd_status)

    topics = sub.add_parser("topics", help="Hot-topic ingest")
    tsub = topics.add_subparsers(dest="topics_cmd", required=True)

    ti = tsub.add_parser("import", help="Import from paste / file / TrendRadar sqlite")
    ti.add_argument("--file", help="Text file of titles")
    ti.add_argument("--paste-file", help="Same as --file (alias)")
    ti.add_argument("--trendradar-db", help="Path to TrendRadar daily .db")
    ti.add_argument("--source", default="", help="Default source label")
    ti.add_argument("--name", default="latest", help="Topics set name")
    ti.add_argument("--limit", type=int, default=40)
    ti.add_argument("--finance-only", action="store_true", default=True)
    ti.add_argument("--all-topics", action="store_true", help="Keep non-finance titles")
    ti.set_defaults(func=_cmd_topics_import)

    tl = tsub.add_parser("list", help="List imported topics")
    tl.add_argument("--name", default="latest")
    tl.set_defaults(func=_cmd_topics_list)

    tr = tsub.add_parser("refresh", help="Auto-fetch today's finance hot topics")
    tr.add_argument("--name", default="latest")
    tr.add_argument("--limit", type=int, default=12)
    tr.add_argument("--all-topics", action="store_true")
    tr.set_defaults(func=_cmd_topics_refresh)

    pipe = sub.add_parser("pipeline", help="End-to-end 成品 generation")
    psub = pipe.add_subparsers(dest="pipeline_cmd", required=True)
    prun = psub.add_parser("run", help="Refresh topics + write + compliance + publish_ready")
    prun.add_argument("--count", type=int, default=3)
    prun.add_argument("--type", choices=["weitoutiao", "article"], default="weitoutiao")
    prun.add_argument("--no-refresh", action="store_true", help="Use existing topics list")
    prun.add_argument(
        "--cursor-native",
        action="store_true",
        help="Cursor-native path (style corpus; queue receipt). Do not paste Cursor tokens.",
    )
    prun.set_defaults(func=_cmd_pipeline_run)

    draft = sub.add_parser("draft", help="Prepare draft workspace / save body")
    dsub = draft.add_subparsers(dest="draft_cmd", required=True)

    dp = dsub.add_parser("prepare", help="Create draft workspace + context_for_cursor.md")
    dp.add_argument("--topic", required=True, help="Topic id from topics list")
    dp.add_argument("--type", choices=["weitoutiao", "article"], default="weitoutiao")
    dp.add_argument("--topics", default="latest", help="Topics set name")
    dp.set_defaults(func=_cmd_draft_prepare)

    dl = dsub.add_parser("list", help="List draft workspaces")
    dl.set_defaults(func=_cmd_draft_list)

    ds = dsub.add_parser("save", help="Overwrite draft.md from file or stdin")
    ds.add_argument("--draft", required=True)
    ds.add_argument("--file", help="Path to markdown body")
    ds.set_defaults(func=_cmd_draft_save)

    review = sub.add_parser("review", help="Compliance + 创作罐头 bridge")
    rsub = review.add_subparsers(dest="review_cmd", required=True)

    rc = rsub.add_parser("check", help="Local compliance pre-check")
    rc.add_argument("--draft", required=True)
    rc.set_defaults(func=_cmd_review_check)

    rz = rsub.add_parser("czgts", help="Build 创作罐头 handoff + optional browser open")
    rz.add_argument("--draft", required=True)
    rz.add_argument("--article-url", default="", help="Published Toutiao article URL")
    rz.add_argument("--author-url", default="", help="Mobile/APP author profile URL")
    rz.add_argument("--open", action="store_true", help="Open deepAnalysis in browser")
    rz.add_argument("--force", action="store_true", help="Continue even with local blocks")
    rz.set_defaults(func=_cmd_review_czgts)

    ex = sub.add_parser("export", help="HITL publish checklist export")
    ex.add_argument("--draft", required=True)
    ex.set_defaults(func=_cmd_export)

    serve = sub.add_parser("serve", help="Minimal local web UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.set_defaults(func=_cmd_serve)

    return p


def main(argv: list[str] | None = None) -> int:
    ensure_dirs()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
