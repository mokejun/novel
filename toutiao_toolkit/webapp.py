"""Minimal local web UI (stdlib only) for the toolkit loop."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .draft_prep import list_drafts, prepare_draft
from .export import export_bundle
from .hot_ingest import get_topic, load_topics, parse_paste, save_topics
from .paths import ROOT
from .review_bridge import build_czgts_bundle, format_report_text, run_local_check
from .style_corpus import corpus_manifest

INDEX = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <title>头条创作者工具箱 MVP</title>
  <style>
    :root { --bg:#f6f1e8; --ink:#1c1a16; --accent:#0b6e4f; --card:#fffdf8; }
    body { font-family: "Source Han Sans SC", "Noto Sans SC", sans-serif;
           background: radial-gradient(1200px 600px at 10% -10%, #dfece6, transparent),
                       linear-gradient(160deg, #f6f1e8, #e8eef2); color: var(--ink);
           margin: 0; padding: 2rem; line-height: 1.5; }
    main { max-width: 920px; margin: 0 auto; }
    h1 { font-family: "Source Serif 4", "Noto Serif SC", serif; font-weight: 700;
         font-size: 2rem; margin: 0 0 .25rem; }
    .sub { opacity: .75; margin-bottom: 1.5rem; }
    section { background: var(--card); border: 1px solid #ddd4c4; border-radius: 12px;
              padding: 1rem 1.25rem; margin-bottom: 1rem; }
    textarea, input, select, button { font: inherit; }
    textarea { width: 100%; min-height: 120px; box-sizing: border-box; }
    button { background: var(--accent); color: white; border: 0; border-radius: 8px;
             padding: .5rem 1rem; cursor: pointer; }
    button.secondary { background: #445; }
    pre { white-space: pre-wrap; background: #111; color: #e8ffe8; padding: 1rem;
          border-radius: 8px; overflow: auto; }
    .row { display: flex; gap: .75rem; flex-wrap: wrap; align-items: center; }
    a { color: var(--accent); }
  </style>
</head>
<body>
<main>
  <h1>头条创作者工具箱</h1>
  <p class="sub">热点 → Cursor 风格草稿（微头条/长文）→ 本地合规 → 创作罐头对接 → 人工发布清单。不自动发文。</p>

  <section>
    <h2>1. 导入热点</h2>
    <p>每行一个标题，可用 <code>标题 | 来源 | 热度</code></p>
    <textarea id="paste" placeholder="A股尾盘放量 | 微博 | 335841"></textarea>
    <p class="row"><button onclick="importTopics()">导入并筛选财经</button></p>
  </section>

  <section>
    <h2>2. 选题 → 准备草稿</h2>
    <div class="row">
      <select id="topic"></select>
      <select id="kind">
        <option value="weitoutiao">微头条</option>
        <option value="article">长文</option>
      </select>
      <button onclick="prepareDraft()">生成 Cursor 任务包</button>
    </div>
    <p id="prepareOut"></p>
  </section>

  <section>
    <h2>3. 审稿 / 罐头 / 导出</h2>
    <div class="row">
      <select id="draft"></select>
      <button onclick="checkDraft()">本地合规</button>
      <button class="secondary" onclick="czgts()">创作罐头对接</button>
      <button class="secondary" onclick="doExport()">导出发布清单</button>
    </div>
    <pre id="out">就绪。</pre>
  </section>

  <section>
    <h2>状态</h2>
    <pre id="status">loading…</pre>
  </section>
</main>
<script>
async function api(path, opts) {
  const r = await fetch(path, opts);
  const t = await r.text();
  try { return JSON.parse(t); } catch { return { raw: t, status: r.status }; }
}
async function refresh() {
  const s = await api('/api/status');
  document.getElementById('status').textContent = JSON.stringify(s, null, 2);
  const topics = await api('/api/topics');
  const sel = document.getElementById('topic');
  sel.innerHTML = '';
  (topics.topics || []).forEach(t => {
    const o = document.createElement('option');
    o.value = t.id; o.textContent = t.title;
    sel.appendChild(o);
  });
  const drafts = await api('/api/drafts');
  const dsel = document.getElementById('draft');
  dsel.innerHTML = '';
  (drafts.drafts || []).forEach(id => {
    const o = document.createElement('option');
    o.value = id; o.textContent = id;
    dsel.appendChild(o);
  });
}
async function importTopics() {
  const text = document.getElementById('paste').value;
  const res = await api('/api/topics/import', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ text })
  });
  document.getElementById('out').textContent = JSON.stringify(res, null, 2);
  refresh();
}
async function prepareDraft() {
  const topic = document.getElementById('topic').value;
  const kind = document.getElementById('kind').value;
  const res = await api('/api/draft/prepare', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ topic, kind })
  });
  document.getElementById('prepareOut').textContent =
    res.path ? ('已创建: ' + res.path + ' — 请在 Cursor 打开 context_for_cursor.md') : JSON.stringify(res);
  refresh();
}
async function checkDraft() {
  const draft = document.getElementById('draft').value;
  const res = await api('/api/review/check?draft=' + encodeURIComponent(draft));
  document.getElementById('out').textContent = res.text || JSON.stringify(res, null, 2);
}
async function czgts() {
  const draft = document.getElementById('draft').value;
  const res = await api('/api/review/czgts', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ draft, force: true })
  });
  document.getElementById('out').textContent = JSON.stringify(res, null, 2);
}
async function doExport() {
  const draft = document.getElementById('draft').value;
  const res = await api('/api/export', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ draft })
  });
  document.getElementById('out').textContent = JSON.stringify(res, null, 2);
}
refresh();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._html(INDEX)
            return
        if parsed.path == "/api/status":
            self._json(
                200,
                {
                    "root": str(ROOT),
                    "style": corpus_manifest(),
                    "topics": len(load_topics()),
                    "drafts": list_drafts(),
                },
            )
            return
        if parsed.path == "/api/topics":
            self._json(200, {"topics": [t.to_dict() for t in load_topics()]})
            return
        if parsed.path == "/api/drafts":
            self._json(200, {"drafts": list_drafts()})
            return
        if parsed.path == "/api/review/check":
            qs = parse_qs(parsed.query)
            draft = (qs.get("draft") or [""])[0]
            report, path = run_local_check(draft)
            self._json(
                200,
                {"text": format_report_text(report), "path": str(path), **report.to_dict()},
            )
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        data = self._read_json()
        try:
            if parsed.path == "/api/topics/import":
                topics = parse_paste(data.get("text") or "", source="web")
                path = save_topics(topics)
                self._json(200, {"saved": str(path), "count": len(topics)})
                return
            if parsed.path == "/api/draft/prepare":
                topic = get_topic(data["topic"])
                if not topic:
                    self._json(400, {"error": "topic not found"})
                    return
                out = prepare_draft(topic, data.get("kind") or "weitoutiao")
                self._json(200, {"path": str(out)})
                return
            if parsed.path == "/api/review/czgts":
                out = build_czgts_bundle(data["draft"], open_browser=False)
                self._json(200, {"handoff": str(out)})
                return
            if parsed.path == "/api/export":
                out = export_bundle(data["draft"])
                self._json(200, {"export": str(out)})
                return
        except Exception as e:  # noqa: BLE001 — surface to local UI
            self._json(400, {"error": str(e)})
            return
        self._json(404, {"error": "not found"})

    def log_message(self, fmt: str, *args) -> None:
        print("[web]", fmt % args)


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Serving toolkit UI on http://{host}:{port}/  (Ctrl+C to stop)")
    print(f"Repo root: {ROOT}")
    httpd.serve_forever()
