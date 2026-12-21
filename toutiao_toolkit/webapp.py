"""Local web UI: 今日选题 → 一键生成成品 → 预览复制."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .agent_write import pending_job, run_cursor_native
from .generate import llm_available, write_backend
from .hot_auto import refresh_today
from .hot_ingest import load_topics
from .paths import ROOT
from .pipeline import list_finished, read_finished, run_today
from .style_corpus import corpus_manifest

INDEX = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <title>头条创作者工具箱 · 今日成品</title>
  <style>
    :root { --bg:#f6f1e8; --ink:#1c1a16; --accent:#0b6e4f; --card:#fffdf8; --muted:#6b6458; }
    body { font-family: "Source Han Sans SC","Noto Sans SC",sans-serif;
           background: radial-gradient(1200px 600px at 10% -10%, #dfece6, transparent),
                       linear-gradient(160deg,#f6f1e8,#e8eef2);
           color: var(--ink); margin:0; padding:1.5rem; line-height:1.55; }
    main { max-width: 980px; margin: 0 auto; }
    h1 { font-family: "Source Serif 4","Noto Serif SC",serif; font-size:1.85rem; margin:0 0 .2rem; }
    .sub { color: var(--muted); margin-bottom: 1.25rem; }
    section { background: var(--card); border:1px solid #ddd4c4; border-radius:12px;
              padding:1rem 1.2rem; margin-bottom:1rem; }
    button { font:inherit; background:var(--accent); color:#fff; border:0; border-radius:8px;
             padding:.55rem 1rem; cursor:pointer; }
    button.secondary { background:#3d4a45; }
    button:disabled { opacity:.5; cursor:wait; }
    .row { display:flex; gap:.6rem; flex-wrap:wrap; align-items:center; }
    ul.topics { list-style:none; padding:0; margin:.6rem 0 0; }
    ul.topics li { padding:.45rem .6rem; border-bottom:1px solid #eee5d6; }
    ul.topics li small { color: var(--muted); }
    .finished { display:grid; gap:.8rem; }
    .card { border:1px solid #e2d8c6; border-radius:10px; padding:.8rem 1rem; background:#fffcf6; }
    .card h3 { margin:.1rem 0 .5rem; font-size:1.05rem; }
    textarea.copy { width:100%; min-height:220px; box-sizing:border-box; font:inherit;
                    line-height:1.55; padding:.7rem; border-radius:8px; border:1px solid #d7cdbc; }
    pre { white-space:pre-wrap; background:#14201b; color:#d9ffe8; padding:.8rem; border-radius:8px; }
    .ok { color:#0b6e4f; font-weight:600; }
    .warn { color:#8a4b08; }
  </style>
</head>
<body>
<main>
  <h1>头条创作者工具箱</h1>
  <p class="sub">自动挖财经热点 → 按「大宝的股事」风格写成稿 → 合规预检 → 可复制成品。不自动发文到头条。</p>

  <section>
    <h2>1. 今日选题</h2>
    <div class="row">
      <button id="btnTopics" onclick="refreshTopics()">刷新今日选题</button>
      <span id="topicMeta" class="sub"></span>
    </div>
    <ul class="topics" id="topicList"><li>加载中…</li></ul>
  </section>

  <section>
    <h2>2. 一键生成今日成品</h2>
    <p class="sub">默认：<strong>Cursor 原生</strong>（风格语料成稿；Cloud Agent 也可直接写/润色成品）。可选再绑第三方 LLM Key 提升质量。<strong>请勿粘贴 Cursor Token</strong>——应用不支持、也不安全。</p>
    <div class="row">
      <label>条数 <input id="count" type="number" min="1" max="5" value="3" style="width:3.5rem"/></label>
      <select id="kind">
        <option value="weitoutiao">微头条</option>
        <option value="article">长文</option>
      </select>
      <button id="btnRun" onclick="runPipeline(false)">一键生成今日成品</button>
      <button id="btnCursor" class="secondary" onclick="runPipeline(true)">用 Cursor 写</button>
    </div>
    <pre id="runLog">就绪。默认走 Cursor 原生成稿；「用 Cursor 写」会排队并立即出成品。</pre>
  </section>

  <section>
    <h2>3. 成品预览（可复制发头条）</h2>
    <div class="finished" id="finished"></div>
  </section>

  <section>
    <h2>状态</h2>
    <pre id="status">…</pre>
  </section>
</main>
<script>
async function api(path, opts) {
  const r = await fetch(path, opts);
  const t = await r.text();
  try { return JSON.parse(t); } catch { return { raw: t, status: r.status }; }
}
function esc(s) {
  return String(s||'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
async function refreshStatus() {
  const s = await api('/api/status');
  document.getElementById('status').textContent = JSON.stringify(s, null, 2);
}
async function refreshTopics(doFetch) {
  const btn = document.getElementById('btnTopics');
  btn.disabled = true;
  try {
    const res = doFetch
      ? await api('/api/topics/refresh', { method:'POST', headers:{'Content-Type':'application/json'}, body:'{}' })
      : await api('/api/topics');
    const topics = res.topics || [];
    document.getElementById('topicMeta').textContent = `共 ${topics.length} 条财经优先热点`;
    const ul = document.getElementById('topicList');
    ul.innerHTML = topics.length ? topics.map(t =>
      `<li><strong>${esc(t.title)}</strong><br/><small>${esc(t.source)} · score ${t.finance_score}</small></li>`
    ).join('') : '<li>暂无选题，请点刷新</li>';
  } finally { btn.disabled = false; refreshStatus(); }
}
async function loadFinished() {
  const res = await api('/api/finished');
  const box = document.getElementById('finished');
  const items = res.items || [];
  if (!items.length) { box.innerHTML = '<p class="sub">还没有成品。点「一键生成今日成品」。</p>'; return; }
  box.innerHTML = '';
  for (const it of items) {
    const detail = await api('/api/finished/' + encodeURIComponent(it.draft_id));
    const body = detail.body || '';
    const div = document.createElement('div');
    div.className = 'card';
    div.innerHTML = `<h3>${esc(it.title || it.draft_id)}</h3>
      <p class="sub">${esc(it.topic||'')} · ${esc(it.engine||'')} ·
        <span class="${it.compliance_ok?'ok':'warn'}">${it.compliance_ok?'合规通过':'需人工改'}</span></p>
      <textarea class="copy" readonly></textarea>
      <p class="row"><button class="secondary" type="button">复制正文</button></p>`;
    const ta = div.querySelector('textarea');
    ta.value = body;
    div.querySelector('button').onclick = async () => {
      await navigator.clipboard.writeText(ta.value);
      div.querySelector('button').textContent = '已复制';
    };
    box.appendChild(div);
  }
}
async function runPipeline(cursorNative) {
  const btn = document.getElementById('btnRun');
  const btnC = document.getElementById('btnCursor');
  btn.disabled = true; btnC.disabled = true;
  document.getElementById('runLog').textContent = cursorNative
    ? 'Cursor 原生写稿中…（排队 + 成稿 + 合规）'
    : '生成中…（拉热点 + 写稿 + 合规）';
  try {
    const count = Number(document.getElementById('count').value || 3);
    const kind = document.getElementById('kind').value;
    const path = cursorNative ? '/api/pipeline/cursor' : '/api/pipeline/run';
    const res = await api(path, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ count, kind, refresh: true })
    });
    document.getElementById('runLog').textContent = JSON.stringify(res, null, 2);
    await refreshTopics(false);
    await loadFinished();
  } finally { btn.disabled = false; btnC.disabled = false; refreshStatus(); }
}
refreshTopics(false); loadFinished(); refreshStatus();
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

    def do_HEAD(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._html(INDEX)
            return
        if path == "/api/status":
            self._json(
                200,
                {
                    "root": str(ROOT),
                    "style": corpus_manifest(),
                    "topics": len(load_topics()),
                    "finished": len(list_finished()),
                    "llm_available": llm_available(),
                    "write_backend": write_backend(),
                    "cursor_job_pending": pending_job() is not None,
                    "note": "Do not paste Cursor tokens. Default write is cursor_native_local.",
                },
            )
            return
        if path == "/api/topics":
            self._json(200, {"topics": [t.to_dict() for t in load_topics()]})
            return
        if path == "/api/finished":
            self._json(200, {"items": list_finished()})
            return
        if path.startswith("/api/finished/"):
            draft_id = path.rsplit("/", 1)[-1]
            try:
                raw = read_finished(draft_id)
            except FileNotFoundError:
                self._json(404, {"error": "not found"})
                return
            # Paste-ready: strip YAML frontmatter for 头条发布
            body = raw
            if raw.startswith("---"):
                parts = raw.split("---", 2)
                if len(parts) >= 3:
                    body = parts[2].lstrip("\n")
            self._json(200, {"draft_id": draft_id, "body": body, "raw": raw})
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        data = self._read_json()
        try:
            if path == "/api/topics/refresh":
                topics = refresh_today(limit=int(data.get("limit") or 12))
                self._json(200, {"topics": [t.to_dict() for t in topics], "count": len(topics)})
                return
            if path == "/api/pipeline/run":
                kind = data.get("kind") or "weitoutiao"
                if kind not in ("weitoutiao", "article"):
                    kind = "weitoutiao"
                result = run_today(
                    count=int(data.get("count") or 3),
                    kind=kind,
                    refresh=bool(data.get("refresh", True)),
                )
                result["write_backend"] = write_backend()
                self._json(200, result)
                return
            if path == "/api/pipeline/cursor":
                kind = data.get("kind") or "weitoutiao"
                if kind not in ("weitoutiao", "article"):
                    kind = "weitoutiao"
                result = run_cursor_native(
                    count=int(data.get("count") or 3),
                    kind=kind,
                    refresh=bool(data.get("refresh", True)),
                )
                self._json(200, result)
                return
        except Exception as e:  # noqa: BLE001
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
