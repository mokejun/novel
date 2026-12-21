# Demo — 自动成品流水线

## 用户要的闭环

刷新今日财经选题 → 一键写成微头条/长文 → 合规 → `publish_ready.md` 可复制发头条。

```bash
python3 -m toutiao_toolkit topics refresh
python3 -m toutiao_toolkit pipeline run --count 3
python3 -m toutiao_toolkit serve --host 0.0.0.0 --port 8765
```

UI：http://127.0.0.1:8765/（Try Live 桌面也可用 http://127.0.0.1:61275/ 代理）

点「刷新今日选题」或「一键生成今日成品」，在「成品预览」复制正文。

## 合规

无财经专业资质 → 硬拦截荐股/收益承诺/跟仓。创作罐头：浏览器深链，用户自登录。

## LLM（可选）

无 Key 时用风格语料本地成稿。绑定 `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `AI_API_KEY` 后自动走模型：  
https://cursor.com/dashboard/apps/security/secrets
