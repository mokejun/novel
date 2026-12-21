"""Module D: HITL publish checklist export (no auto-publish)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .compliance import check_draft
from .draft_prep import draft_dir, read_draft_body
from .paths import EXPORTS_DIR, ensure_dirs


CHECKLIST = [
    "题文一致；无强迫式/严重夸张标题",
    "无个股买卖指令、跟仓、收益承诺（已确认无财经专业资质 — 硬要求）",
    "关键数据可核对；传闻已标注不确定",
    "含风险提示 / 不构成投资建议",
    "有个人观察或经历，非大段搬运拼凑",
    "时效词（今天/本周）与真实交易日一致",
    "话题标签与正文相关",
    "作者已通读并至少改过一处「像自己」的句子",
    "本地合规预检无 block",
    "（可选）已在创作罐头完成内容/作者分析并吸收建议",
    "确认：由人工在头条后台粘贴发布 — 本工具不自动发文",
]


def export_bundle(draft_id: str) -> Path:
    ensure_dirs()
    body = read_draft_body(draft_id)
    report = check_draft(body)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = EXPORTS_DIR / f"{draft_id}_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "final_draft.md").write_text(body, encoding="utf-8")
    (out_dir / "compliance.json").write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        f"# 发布前人工清单 — {draft_id}",
        "",
        f"导出时间: {datetime.now(timezone.utc).isoformat()}",
        f"本地合规 ok_to_send_external: {report.ok_to_send_external}",
        "",
        "## Checklist",
        "",
    ]
    for item in CHECKLIST:
        lines.append(f"- [ ] {item}")
    lines.extend(
        [
            "",
            "## 使用方式",
            "",
            "1. 勾完清单后，复制 `final_draft.md` 到今日头条创作后台。",
            "2. 不要把本目录提交到公开仓库若含未发布观点。",
            "3. 创作罐头对接说明见草稿目录下 `czgts_handoff.md`（若已生成）。",
            "",
        ]
    )
    (out_dir / "PUBLISH_CHECKLIST.md").write_text("\n".join(lines), encoding="utf-8")

    # convenience pointer in draft folder
    pointer = draft_dir(draft_id) / "last_export.txt"
    pointer.write_text(str(out_dir), encoding="utf-8")
    return out_dir
