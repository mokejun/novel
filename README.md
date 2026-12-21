# 今日头条财经创作者工具箱

在 Cursor 环境仓库 `mokejun/novel` 内的 MVP：**热点发现 → 风格草稿（含微头条）→ 本地合规预检 → 创作罐头对接 → 人工发布清单**。

不自动发文到头条；MVP **不需要** DeepSeek/OpenAI API Key——写稿由 **Cursor Agent + prompt packs** 完成。

## 快速开始

```bash
# 需要 Python 3.11+（仅标准库；命令用 python3）
cd /path/to/novel

# 状态
python3 -m toutiao_toolkit status

# 1) 导入热点（粘贴文件 / 标准输入 / 可选 TrendRadar sqlite）
python3 -m toutiao_toolkit topics import --file data/topics/sample_paste.txt
python3 -m toutiao_toolkit topics list

# 2) 为选题准备 Cursor 写稿任务包（微头条或长文）
python3 -m toutiao_toolkit draft prepare --topic <TOPIC_ID> --type weitoutiao
# 然后在 Cursor 打开 data/drafts/<id>/context_for_cursor.md，让 Agent 生成并覆盖 draft.md

# 3) 本地合规预检
python3 -m toutiao_toolkit review check --draft <DRAFT_ID>

# 4) 创作罐头对接（生成 handoff + 深链；不收集 Cookie）
python3 -m toutiao_toolkit review czgts --draft <DRAFT_ID> --open
# 若已发布文章，可附链接：
# python3 -m toutiao_toolkit review czgts --draft <DRAFT_ID> --article-url 'https://www.toutiao.com/article/...'

# 5) 导出人工发布清单
python3 -m toutiao_toolkit export --draft <DRAFT_ID>

# 可选：本地网页 UI
python3 -m toutiao_toolkit serve --port 8765
# 打开 http://127.0.0.1:8765/
```

### TrendRadar（可选）

若本机已有 TrendRadar 日库：

```bash
python3 -m toutiao_toolkit topics import --trendradar-db /path/to/output/news/YYYY-MM-DD.db
```

未安装时用粘贴/导入即可（tophub、划水摸鱼仅作人工参考源）。

## 目录

| 路径 | 说明 |
|---|---|
| `toutiao_toolkit/` | CLI + 模块 A/B/C/D |
| `data/style/` | 「大宝的股事」风格档案与样本 |
| `data/topics/` | 热点列表 JSON / 粘贴样例 |
| `data/drafts/` | 每次写稿工作区 |
| `data/exports/` | 发布清单导出 |
| `prompts/` | Cursor 写稿提示词包 |
| `DEMO.md` | 演示与对接说明 |

## 创作罐头怎么对接

公开能力在 [账号内容分析](https://www.czgts.cn/v1/aiTools/deepAnalysis)（路径：AI工具 → 账号内容分析 → 内容分析 / 作者分析）。

- **输入**：头条/百家号**内容链接**，或 APP/手机浏览器**作者主页链接**（以页面说明为准；PC 主页可能不支持）。
- **本工具**：先跑本地合规（荐股/收益承诺/风险提示等）；再生成 `czgts_handoff.md` 并打开深链。
- **不会**：抓取罐头私有 API、保存你的登录 Cookie/密码。
- **Blocker**：罐头若要求登录，请你在浏览器自行登录；未发布稿通常需先完成本地审阅（罐头表单吃的是链接不是正文）。

## 合规默认

财经专业资质 **已确认无** → 硬拦截荐股 / 收益承诺 / 跟仓话术并默认剥离；强制风险提示；「去 AI 味」= 风格保真，不是检测器对抗。创作罐头保持浏览器深链/handoff（用户自行登录）。

## 可选后续

设置 `AI_API_KEY` + LiteLLM 做离线批处理生成（未接入 MVP）。官方若提供创作罐头 API Key，可经 `CZGTS_API_KEY` 扩展（占位，未调用未文档接口）。
