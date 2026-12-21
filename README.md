# 今日头条财经创作者工具箱

自动挖财经热点 → 按「大宝的股事」风格写成稿 → 本地合规 → **可复制成品**（微头条 / 长文）。不自动发文到头条。

## 一键用法

```bash
python3 -m toutiao_toolkit topics refresh
python3 -m toutiao_toolkit pipeline run --count 3              # 默认 Cursor 原生成稿
python3 -m toutiao_toolkit pipeline run --count 3 --cursor-native  # 显式 Cursor 路径 + 任务回执
python3 -m toutiao_toolkit serve --host 0.0.0.0 --port 8765
# 打开 http://127.0.0.1:8765/ →「一键生成」或「用 Cursor 写」→ 复制正文
```

成品在 `data/exports/publish_ready_*.md`。

## 写稿引擎（能不能用 Cursor Token？）

**不能、也不应该**把 Cursor 会话 / API Token 粘贴进本应用当 LiteLLM Key。不安全，也不被支持。

当前环境探测：`$CURSOR_AGENT_SOCKET` 只提供 meta-data / OIDC，**没有** chat completions 模型接口可供应用直接调用。

| 路径 | 说明 |
|---|---|
| **Cursor 原生（默认）** | 无第三方 Key 时用风格语料本地成稿；Cloud Agent 可直接跑 `pipeline run` 或润色 `publish_ready.md`。UI「用 Cursor 写」走此路径。 |
| **第三方 LLM（可选）** | 在 [Apps > App Secrets](https://cursor.com/dashboard/apps/security/secrets) 绑定 `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` / `AI_API_KEY` 后，进程内自动走模型。 |

账号**无财经专业资质**：硬禁止荐股 / 收益承诺 / 跟仓话术；强制风险提示。

## 创作罐头

`pipeline` 会生成 `czgts_handoff.md`；浏览器自行登录 [内容分析](https://www.czgts.cn/v1/aiTools/deepAnalysis)。工具不存 Cookie。

## 目录

| 路径 | 说明 |
|---|---|
| `toutiao_toolkit/` | CLI / 热点 / 生成 / 流水线 / Web |
| `data/style/` | 风格档案与样本 |
| `data/exports/publish_ready_*.md` | 可发布成品 |
| `data/jobs/` | Cursor 写稿任务回执 |
| `prompts/` | 写稿提示词（第三方 LLM 路径） |

详见 `DEMO.md`。
