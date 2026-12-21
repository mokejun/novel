"""Module C: local compliance + 创作罐头 legitimate workflow bridge."""

from __future__ import annotations

import json
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .compliance import ComplianceReport, check_draft
from .draft_prep import draft_dir, read_draft_body
from .paths import CZGTS_DEEP_ANALYSIS, CZGTS_OFFICIAL_TOOLS, EXPORTS_DIR, ensure_dirs


def run_local_check(draft_id: str) -> tuple[ComplianceReport, Path]:
    body = read_draft_body(draft_id)
    report = check_draft(body)
    out = draft_dir(draft_id) / "compliance_report.json"
    out.write_text(
        json.dumps(
            {
                "draft_id": draft_id,
                "checked_at": datetime.now(timezone.utc).isoformat(),
                **report.to_dict(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return report, out


def build_czgts_bundle(
    draft_id: str,
    *,
    article_url: str = "",
    author_url: str = "",
    open_browser: bool = False,
) -> Path:
    """
    Legitimate integration surface for 创作罐头:
    - Deep-link to public UI (账号内容分析 → 内容分析 / 作者分析)
    - Export a handoff markdown the user pastes/controls in their own session
    - Does NOT scrape private APIs or handle user passwords/cookies

    Note: czgts deepAnalysis expects a Toutiao/Baijiahao *content link* or
    mobile author link — not pasted body. For unpublished drafts, user should
    either (a) publish privately/first then paste URL, or (b) use local check +
    optional paste of draft into their own czgts session if the product allows.
    """
    ensure_dirs()
    report, _ = run_local_check(draft_id)
    body = read_draft_body(draft_id)
    ddir = draft_dir(draft_id)

    # Prefer content analysis; author tab as secondary
    deep_url = CZGTS_DEEP_ANALYSIS
    # Some SPAs ignore query params; still document them for future official API.
    if article_url:
        deep_url = f"{CZGTS_DEEP_ANALYSIS}?tab=content&url={quote(article_url, safe='')}"
    elif author_url:
        deep_url = f"{CZGTS_DEEP_ANALYSIS}?tab=author&url={quote(author_url, safe='')}"

    handoff = f"""# 创作罐头对接说明（合法工作流）

生成时间: {datetime.now(timezone.utc).isoformat()}
草稿: `{draft_id}`

## 本地合规预检

- ok_to_send_external: **{report.ok_to_send_external}**
- findings: {len(report.findings)}

若存在 `block` 级问题，请先改 `draft.md` 再对接罐头。

## 官方入口（请用你自己的账号登录，本工具不收集 Cookie）

1. AI 工具总览: {CZGTS_OFFICIAL_TOOLS}
2. 账号内容分析: {CZGTS_DEEP_ANALYSIS}
3. 建议打开链接: {deep_url}

路径：AI工具 → 账号内容分析 → **内容分析**（或作者分析）。

### 内容分析输入
- 粘贴 **头条号 / 百家号内容链接**（发布后的文章 URL）
- 公开页不接受纯正文粘贴；未发布稿请先完成本地审阅与人工修改

### 作者分析输入
- 粘贴头条 **APP/手机浏览器** 作者主页链接（PC 个人主页暂不支持，以罐头页面说明为准）

## 本草稿正文（便于你对照修改；不要把账号密码发给任何脚本）

```markdown
{body}
```

## 建议你在罐头侧关注的维度（对照公开宣传）

- 标题预警 / 正文质量
- 违规词与敏感表述
- 原创评分 / 错别字
- 观点是否清晰、有无信息增量（自建补充）

## Blocker 说明

若罐头提交需要登录：请在浏览器自行登录 czgts.cn。本仓库**不会**替你保存登录态。
未发现公开文档化的官方 REST API；若你后续拿到官方 API Key，可把密钥放环境变量 `CZGTS_API_KEY`（当前 CLI 仅预留，不调用未文档接口）。
"""

    out = ddir / "czgts_handoff.md"
    out.write_text(handoff, encoding="utf-8")

    meta: dict[str, Any] = {
        "draft_id": draft_id,
        "deep_analysis_url": deep_url,
        "article_url": article_url,
        "author_url": author_url,
        "local_ok": report.ok_to_send_external,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    (ddir / "czgts_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # also drop a copy under exports for convenience
    export_copy = EXPORTS_DIR / f"{draft_id}_czgts_handoff.md"
    export_copy.write_text(handoff, encoding="utf-8")

    if open_browser:
        webbrowser.open(deep_url)

    return out


def format_report_text(report: ComplianceReport) -> str:
    lines = [
        f"ok_to_send_external: {report.ok_to_send_external}",
        f"findings: {len(report.findings)}",
        "",
    ]
    for f in report.findings:
        lines.append(f"- [{f.severity}] {f.code}: {f.message}" + (f" «{f.snippet}»" if f.snippet else ""))
    return "\n".join(lines)
