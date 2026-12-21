# 今日头条财经创作者工具箱

自动挖财经热点 → 按「大宝的股事」风格写成稿 → 本地合规 → **可复制成品**（微头条 / 长文）。不自动发文到头条。

## 一键用法

```bash
python3 -m toutiao_toolkit topics refresh          # 今日选题（华尔街见闻/财联社等）
python3 -m toutiao_toolkit pipeline run --count 3  # 生成今日成品
python3 -m toutiao_toolkit serve --host 0.0.0.0 --port 8765
# 打开 http://127.0.0.1:8765/ →「一键生成今日成品」→ 复制正文
```

成品在 `data/exports/publish_ready_*.md`，并在网页「成品预览」里可一键复制。

## 写稿引擎

1. **有 Key**：读取环境变量 `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `AI_API_KEY`（可选 `AI_API_BASE`、`AI_MODEL`）自动成稿。  
2. **无 Key**：用风格语料本地成稿（合规硬拦截仍生效）。可在 [Apps > App Secrets](https://cursor.com/dashboard/apps/security/secrets) 绑定上述密钥后增强质量。

账号**无财经专业资质**：硬禁止荐股 / 收益承诺 / 跟仓话术；强制风险提示。

## 创作罐头

`pipeline` 会生成 `czgts_handoff.md`；浏览器自行登录 [内容分析](https://www.czgts.cn/v1/aiTools/deepAnalysis)。工具不存 Cookie。

## 目录

| 路径 | 说明 |
|---|---|
| `toutiao_toolkit/` | CLI / 热点 / 生成 / 流水线 / Web |
| `data/style/` | 风格档案与样本 |
| `data/exports/publish_ready_*.md` | 可发布成品 |
| `prompts/` | 写稿提示词（LLM 路径） |

详见 `DEMO.md`。
