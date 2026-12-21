"""Auto-write drafts: LLM if API key present, else style-faithful local composer."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from typing import Literal

from .compliance import check_draft, strip_default_violations
from .hot_ingest import TopicCard
from . import style_corpus

DraftKind = Literal["weitoutiao", "article"]

RISK = (
    "风险提示：以上内容仅为个人经验分享，不构成任何投资建议。"
    "股市有风险，入市需谨慎。"
)
TAGS = "#今日复盘# #今日A股# #股市分析# #股市点评# #A股#"


def _env_key() -> tuple[str, str] | None:
    """Return (provider, api_key) if any known key is set."""
    for name, provider in (
        ("DEEPSEEK_API_KEY", "deepseek"),
        ("OPENAI_API_KEY", "openai"),
        ("AI_API_KEY", "openai_compatible"),
    ):
        val = (os.environ.get(name) or "").strip()
        if val:
            return provider, val
    return None


def llm_available() -> bool:
    return _env_key() is not None


def write_backend() -> dict[str, str | bool]:
    """
    How writing works in this environment.

    There is no supported way to paste a Cursor session/API token into the app
    as a LiteLLM-style key. Cloud Agent sockets expose meta-data/OIDC only —
    not chat completions. Cursor-native writing = Agent runs the pipeline
    (or polish publish_ready.md); in-process default without third-party keys
    is the style-corpus composer.
    """
    if llm_available():
        provider, _ = _env_key()  # type: ignore[misc]
        return {
            "mode": "external_llm",
            "label": f"第三方模型（{provider}）",
            "cursor_token_supported": False,
            "default_without_key": "local_style",
        }
    # Prefer naming the default as Cursor-native local path (no external key)
    return {
        "mode": "cursor_native_local",
        "label": "Cursor 原生默认：风格语料成稿（Cloud Agent 可再润色成品）",
        "cursor_token_supported": False,
        "default_without_key": "local_style",
    }


def _chat_completion(system: str, user: str) -> str | None:
    keyed = _env_key()
    if not keyed:
        return None
    provider, key = keyed
    if provider == "deepseek":
        url = "https://api.deepseek.com/chat/completions"
        model = os.environ.get("AI_MODEL", "deepseek-chat")
    else:
        base = os.environ.get("AI_API_BASE", "https://api.openai.com/v1").rstrip("/")
        url = f"{base}/chat/completions"
        model = os.environ.get("AI_MODEL", "gpt-4o-mini")

    payload = {
        "model": model,
        "temperature": 0.85,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, TimeoutError):
        return None


def _load_system_prompt(kind: DraftKind) -> str:
    name = "draft_weitoutiao.md" if kind == "weitoutiao" else "draft_article.md"
    from .paths import PROMPTS_DIR

    path = PROMPTS_DIR / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _seed(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


def _topic_angle(title: str) -> dict[str, str]:
    """Map a hotspot title to a 大宝-style angle (title + focus), no stock picks."""
    t = title
    if re.search(r"养老金|消费|以旧换新", t):
        return {
            "hook": "别被早报带节奏！",
            "focus": "养老金上调、消费扩容、外盘调整这类宏观消息",
            "point": "宏观利好可以记一笔，别立刻换成仓位冲动",
            "ask": "你看到养老金、消费政策，第一反应是更安心，还是更想动手？",
        }
    if re.search(r"美联储|通胀|降息|加息", t):
        return {
            "hook": "外盘日程又满了！",
            "focus": "美联储、通胀数据、降息预期这类外盘日程",
            "point": "日程可以盯，别让每一次数据把心态打乱",
            "ask": "你更怕外盘波动，还是更怕自己跟着新闻频繁改主意？",
        }
    if re.search(r"黄金|白银|货币", t):
        return {
            "hook": "黄金又被拿来说事！",
            "focus": "黄金、货币信用、宏观叙事这类话题",
            "point": "叙事可以听，仓位只能按自己承受力来",
            "ask": "你看黄金消息，是在找安全感，还是在找追涨借口？",
        }
    if re.search(r"AI|科技|纳指|盈利", t):
        return {
            "hook": "AI叙事别追太满！",
            "focus": "AI盈利、科技叙事、外盘预期差这类话题",
            "point": "故事再热闹，也要留给自己容错空间",
            "ask": "你现在更怕踏空科技叙事，还是更怕高位接情绪？",
        }
    if re.search(r"证监会|违法|避雷|查处", t):
        return {
            "hook": "监管出手，先把纪律摆正！",
            "focus": "监管查处、避雷提醒这类消息",
            "point": "避雷不是吓人，是提醒你别碰自己看不懂的坑",
            "ask": "你平时避雷靠消息，还是靠自己的仓位纪律？",
        }
    # Generic finance hotspot
    short = re.sub(r"[｜|].*$", "", t)
    short = re.sub(r"[【】\[\]]", "", short).strip()
    short = short[:28] + ("…" if len(short) > 28 else "")
    return {
        "hook": "降低预期！",
        "focus": f"「{short}」这类热点",
        "point": "热点可以跟踪，操作别被标题绑架",
        "ask": "你今天更怕踏空，还是更怕乱操作？",
    }


def compose_local(topic: TopicCard, kind: DraftKind = "weitoutiao") -> str:
    """
    Style-faithful local composer (no external LLM).
    Topic-aware 大宝微头条 rhythm; never emits 荐股 / 收益承诺.
    """
    angle = _topic_angle(topic.title)
    seed = _seed(topic.title + kind)
    voice_pool = [
        "我跟你说句实在话",
        "战略上保持乐观，战术上要保持谨慎",
        "模糊的正确就可以了",
        "主动权永远在自己手里",
        "泥沙俱下的时候，更要守纪律",
        "别急着证明自己看对了",
        "少看赚钱的例子，多看亏钱的例子",
        "没有机会的时候还是不要硬上",
    ]
    v1 = voice_pool[seed % len(voice_pool)]
    v2 = voice_pool[(seed // 7) % len(voice_pool)]
    if v2 == v1:
        v2 = voice_pool[(seed // 3 + 1) % len(voice_pool)]

    hook = angle["hook"]
    focus = angle["focus"]
    point = angle["point"]
    ask = angle["ask"]

    if kind == "weitoutiao":
        body = f"""{hook}

今天刷到{focus}，评论区又容易两极分化：一边觉得机会来了，一边又开始睡不着。{v1}：{point}。

散户亏钱，很多时候不是因为消息知道得太晚，是节奏太快——刚恐慌就想割，刚兴奋就想追。这个阶段更适合把预期降下来，先问自己能不能睡得着，再谈别的。

{v2}。机会从来不是追出来的，是等出来、筛出来的。{ask}评论区聊聊。

{RISK}
{TAGS}
"""
        return body.strip() + "\n"

    body = f"""标题：面对{focus}，散户先把节奏摆正

一、钩子
{focus}一出来，朋友圈和评论区就容易吵起来。我更关心一件事——你有没有被情绪推着走。

二、怎么看（原则，不点名买卖）
{point}。消息可以跟踪，决策只能落在自己的承受力上。仓位重到失眠，再「正确」也贵；仓位轻到睡得着，才谈得上耐心。

三、可执行原则
1. 先降预期，再谈操作节奏
2. 不追情绪高潮，不在恐慌里证明自己
3. 只做认知范围内的事，主动权留在自己手里

四、互动
{ask}评论区说说你的第一反应。

{RISK}
{TAGS}
"""
    return body.strip() + "\n"


def auto_revise(text: str) -> str:
    """One-pass compliance repair: strip blocked phrases, ensure risk + tags."""
    out = strip_default_violations(text)
    out = re.sub(r"(【已剥离[^】]+】\s*){2,}", "【已做合规弱化】", out)
    if "风险提示" not in out and "不构成" not in out:
        out = out.rstrip() + "\n\n" + RISK + "\n"
    if "#今日A股#" not in out and "#A股#" not in out:
        out = out.rstrip() + "\n" + TAGS + "\n"
    report = check_draft(out)
    if report.ok_to_send_external:
        return out
    first = out.splitlines()[0] if out.strip() else "降低预期！"
    safe = f"""{first}

这条内容已按无财经专业资质要求重写：只谈情绪与仓位原则，不点名买卖个股，不做收益承诺。

把预期放低一点，把节奏放慢一点。热点可以跟踪，操作不能被标题绑架。主动权留在自己手里。

{RISK}
{TAGS}
"""
    return safe


def generate_draft(topic: TopicCard, kind: DraftKind = "weitoutiao") -> tuple[str, str]:
    """
    Returns (body, engine) where engine is 'llm' | 'local'.
    Always compliance-passes via auto_revise.
    """
    engine = "local"
    body: str | None = None
    if llm_available():
        system = _load_system_prompt(kind)
        user = (
            f"选题标题：{topic.title}\n来源：{topic.source}\n"
            f"请直接输出可发布正文（含标题行、风险提示、话题标签）。"
        )
        body = _chat_completion(system, user)
        if body:
            engine = "llm"
    if not body:
        body = compose_local(topic, kind)
        engine = "cursor_native"  # style corpus; no Cursor token / no third-party key
    body = auto_revise(body)
    return body, engine
