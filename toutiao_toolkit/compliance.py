"""Light in-house compliance pre-check (before 创作罐头)."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Finding:
    severity: str  # block | warn | info
    code: str
    message: str
    snippet: str = ""


@dataclass
class ComplianceReport:
    ok_to_send_external: bool
    findings: list[Finding] = field(default_factory=list)
    stripped_preview: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok_to_send_external": self.ok_to_send_external,
            "findings": [asdict(f) for f in self.findings],
            "stripped_preview": self.stripped_preview,
        }


# Confirmed 2026-12-21: account has NO 头条财经专业资质 → hard-block 荐股 / 收益承诺 / 跟仓.
STOCK_PICK = re.compile(
    r"(买入|卖出|加仓|减仓|建仓|清仓|满仓|抄底买入|跟我买|核心标的|"
    r"推荐(?:一只|这只|该股)|目标价|必涨|必跌|"
    r"(?:股票代码|代码)[:：]?\s*\d{6}|"
    r"(?:关注|布局)\s*[\u4e00-\u9fff]{2,8}(?:股份|集团|科技|银行)?)",
    re.I,
)

RETURN_PROMISE = re.compile(
    r"(稳赚|必赚|保证收益|收益率?\s*\d+%|一年至少赚|成功率超过|"
    r"稳赚不赔|翻倍必达|躺赚)",
    re.I,
)

FOLLOW_TRADE = re.compile(
    r"(照着做|直接抄作业|跟仓|带单|内部消息|内幕|私信(?:我|领取)|加我微信)",
    re.I,
)

CLICKBAIT = re.compile(
    r"(震惊|不看后悔|史上最|必须马上|再不看就|重磅内幕)",
)

RISK_HINT = re.compile(
    r"(风险提示|不构成(?:任何)?投资建议|入市需谨慎|个人经验分享)",
)


def strip_default_violations(text: str) -> str:
    """Soft rewrite helpers for preview — does not claim perfect sanitization."""
    out = text
    out = STOCK_PICK.sub("【已剥离买卖/荐股表述】", out)
    out = RETURN_PROMISE.sub("【已剥离收益承诺】", out)
    out = FOLLOW_TRADE.sub("【已剥离跟仓话术】", out)
    return out


def check_draft(text: str, *, require_risk_hint: bool = True) -> ComplianceReport:
    findings: list[Finding] = []

    for m in STOCK_PICK.finditer(text):
        findings.append(
            Finding(
                severity="block",
                code="stock_picking",
                message="疑似荐股/买卖指令表述（账号无财经专业资质 — 硬拦截）",
                snippet=m.group(0),
            )
        )
    for m in RETURN_PROMISE.finditer(text):
        findings.append(
            Finding(
                severity="block",
                code="return_promise",
                message="疑似收益承诺或绝对化赚钱话术（无资质 — 硬拦截）",
                snippet=m.group(0),
            )
        )
    for m in FOLLOW_TRADE.finditer(text):
        findings.append(
            Finding(
                severity="block",
                code="follow_trade",
                message="疑似跟仓/抄作业/引流私聊话术（无资质 — 硬拦截）",
                snippet=m.group(0),
            )
        )
    for m in CLICKBAIT.finditer(text):
        findings.append(
            Finding(
                severity="warn",
                code="clickbait",
                message="疑似标题党/强迫点击用语，可能触发信用分",
                snippet=m.group(0),
            )
        )

    if require_risk_hint and not RISK_HINT.search(text):
        findings.append(
            Finding(
                severity="warn",
                code="missing_risk_hint",
                message="缺少风险提示 /「不构成投资建议」类声明",
            )
        )

    # Template AI smell — advisory only (style fidelity, not detector evasion)
    if re.search(r"核心逻辑[\s\S]{0,40}核心标的[\s\S]{0,40}操作思路", text):
        findings.append(
            Finding(
                severity="info",
                code="template_smell",
                message="出现「核心逻辑/核心标的/操作思路」三件套，建议改写为口语编号结构",
            )
        )
    if text.count("✅") + text.count("⭐") + text.count("⚠️") >= 5:
        findings.append(
            Finding(
                severity="info",
                code="emoji_list_smell",
                message="emoji 清单偏多，微头条真声通常更少用",
            )
        )

    blocks = [f for f in findings if f.severity == "block"]
    return ComplianceReport(
        ok_to_send_external=len(blocks) == 0,
        findings=findings,
        stripped_preview=strip_default_violations(text),
    )
