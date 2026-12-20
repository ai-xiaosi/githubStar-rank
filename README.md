<div align="center">

# 📡 GitHub 飙升雷达 · GitHubStarRadar

**谁在涨、涨了多少、到底是做什么的 —— 一屏看完，还都是中文**

不再靠「感觉热门」挑项目。直接用 GitHub 官方 star 事件自己算榜：**日榜 · 周榜 · 月榜 · 总榜**，
再给每个项目配一段 AI 生成的全中文介绍 —— **打开就是中文周榜、中文飙升榜，每个项目是干嘛的一眼懂，不用再猜。**

> 💡 **全中文亮点**：榜单页全中文 ｜ 每个项目都有 AI 中文简介（120–250 字）｜ 中文周榜 / 中文月榜 / 中文飙升榜 ｜ 英文项目不用啃 README，悬停即看中文

<a href="https://git.ldquanyi.cn/" target="_blank" rel="noopener">🌐 <b>在线演示 → git.ldquanyi.cn</b></a>

`Docker` 一条命令自托管 ｜ 数据全部落在你自己的 PostgreSQL ｜ 前端零构建、离线可用

</div>

---

## 一、这是个什么东西

GitHub 每天都在冒新项目，但「**最近谁在涨**」这件事没有现成答案：

- Trending 页只看当天，**翻页就没了** —— 没有历史、没有曲线、不能筛选；
- star 总量榜看不出「本周新增多少」，老牌项目永远排在最前面；
- 想找「**最近一周涨得最快的 AI 项目**」「**近 30 天 star 增长最多的 Rust 项目**」—— 无处可查；
- 想知道一个英文项目到底做什么，还得点进去硬啃 README。

**GitHub 飙升雷达**把这件事做成一套自托管服务：定期同步每个仓库的 star 历史 → 按真实 star 增量算出日/周/月/总榜 → 用你自己配置的大模型给项目写中文概要 → 用暗色数据大屏 + 榜单筛选页 + 项目详情页展示。

全流程跑在你自己机器上，**不依赖任何第三方统计服务**。

### 它能回答什么

| 你想知道的 | 打开哪个 |
|---|---|
| 最近一周涨 star 最快的是谁？ | **周榜** |
| 今天冒出来的新兴项目有哪些？ | **日榜**（数据不足时自动降级为近 7 天日均） |
| 过去 30 天 star 增长最多的是谁？ | **月榜** |
| GitHub 上最著名的项目排行？ | **总榜**（全库按 star 总量） |
| 某个项目的 star 曲线、最近涨了多少？ | 项目详情页（每周新增柱状 + 累计折线） |
| 这个英文项目到底是做什么的？ | AI 中文概要（榜单里直接看，不用点进去） |
| 怎么持续监控某类项目、盯住涨星异常？ | 关注提醒 + 定时任务 + 历史快照回看 |

---

## 二、界面预览

| <img src="docs/截图/reg_index.png" width="430"> | <img src="docs/截图/rank_v2.png" width="430"> |
|:---:|:---:|
| **① 数据大屏** —— 核心指标 · 语言/协议分布 · 每周新增柱状 · 总榜 Top100 | **② 榜单 · 筛选** —— 日/周/月/总榜切换 + 关键词 / 语言 / 协议筛选 |
| <img src="docs/截图/reg_detail.png" width="430"> | <img src="docs/截图/reg_system.png" width="430"> |
| **③ 项目详情** —— star 增长曲线 · AI 中文概要 · 版本迭代备注 | **④ 采集与调度** —— 补全详情 / 采集 star 历史 / 缺口一键补齐 |

> 点任意图片或访问 <a href="https://git.ldquanyi.cn/" target="_blank" rel="noopener"><b>https://git.ldquanyi.cn/</b></a> 亲自翻一遍。

---

## 三、上周飙升 TOP 50（2026-W51）

> 口径：**周榜 star 净增排名**，取本库 `gh_rank_snapshot` 的 `week / 2026-W51`（2026-12-14 ~ 2026-12-20）gain 榜前 50 名。增量来自 GitHub 官方 stargazers 历史，不是本地两次快照相减。本段由 `scripts/weekly_doc_sync.sh` 每周自动重写。

| # | 项目 | 语言 | 协议 | 本周新增 |
|---|---|---|---|---|
| 1 | [`stablyai/orca`](https://github.com/stablyai/orca) | TypeScript | MIT | +16,328 |
| 2 | [`heygen-com/hyperframes`](https://github.com/heygen-com/hyperframes) | TypeScript | Apache-2.0 | +8,441 |
| 3 | [`mattpocock/skills`](https://github.com/mattpocock/skills) | Shell | MIT | +6,800 |
| 4 | [`pingdotgg/t3code`](https://github.com/pingdotgg/t3code) | TypeScript | MIT | +6,397 |
| 5 | [`DietrichGebert/ponytail`](https://github.com/DietrichGebert/ponytail) | JavaScript | MIT | +4,388 |
| 6 | [`shanraisshan/claude-code-best-practice`](https://github.com/shanraisshan/claude-code-best-practice) | HTML | MIT | +4,314 |
| 7 | [`obra/superpowers`](https://github.com/obra/superpowers) | Shell | MIT | +3,721 |
| 8 | [`mksglu/context-mode`](https://github.com/mksglu/context-mode) | TypeScript | Other | +3,451 |
| 9 | [`debpalash/VoiceStudio`](https://github.com/debpalash/VoiceStudio) | Python | AGPL-3.0 | +3,368 |
| 10 | [`deepseek-ai/deepseek-harness`](https://github.com/deepseek-ai/deepseek-harness) | TypeScript | MIT | +3,267 |
| 11 | [`sindresorhus/awesome`](https://github.com/sindresorhus/awesome) | — | CC0-1.0 | +3,211 |
| 12 | [`NousResearch/hermes-agent`](https://github.com/NousResearch/hermes-agent) | Python | MIT | +3,061 |
| 13 | [`affaan-m/ECC`](https://github.com/affaan-m/ECC) | JavaScript | MIT | +2,898 |
| 14 | [`VoltAgent/awesome-design-md`](https://github.com/VoltAgent/awesome-design-md) | — | MIT | +2,730 |
| 15 | [`tt-a1i/archify`](https://github.com/tt-a1i/archify) | JavaScript | MIT | +2,699 |
| 16 | [`vectorize-io/hindsight`](https://github.com/vectorize-io/hindsight) | Python | MIT | +2,557 |
| 17 | [`Leonxlnx/taste-skill`](https://github.com/Leonxlnx/taste-skill) | JavaScript | MIT | +2,448 |
| 18 | [`pbakaus/impeccable`](https://github.com/pbakaus/impeccable) | JavaScript | Apache-2.0 | +2,445 |
| 19 | [`nextlevelbuilder/ui-ux-pro-max-skill`](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Python | MIT | +2,381 |
| 20 | [`calesthio/OpenMontage`](https://github.com/calesthio/OpenMontage) | Python | AGPL-3.0 | +2,381 |
| 21 | [`chen08209/FlClash`](https://github.com/chen08209/FlClash) | Dart | GPL-3.0 | +2,345 |
| 22 | [`Graphify-Labs/graphify`](https://github.com/Graphify-Labs/graphify) | Python | Apache-2.0 | +2,292 |
| 23 | [`Panniantong/Agent-Reach`](https://github.com/Panniantong/Agent-Reach) | Python | MIT | +2,246 |
| 24 | [`anthropics/skills`](https://github.com/anthropics/skills) | Python | — | +2,211 |
| 25 | [`blader/humanizer`](https://github.com/blader/humanizer) | Python | MIT | +2,196 |
| 26 | [`firecrawl/firecrawl`](https://github.com/firecrawl/firecrawl) | TypeScript | AGPL-3.0 | +2,042 |
| 27 | [`tashfeenahmed/freellmapi`](https://github.com/tashfeenahmed/freellmapi) | TypeScript | MIT | +2,008 |
| 28 | [`awesome-selfhosted/awesome-selfhosted`](https://github.com/awesome-selfhosted/awesome-selfhosted) | — | Other | +1,965 |
| 29 | [`commaai/openpilot`](https://github.com/commaai/openpilot) | Python | MIT | +1,886 |
| 30 | [`anomalyco/opencode`](https://github.com/anomalyco/opencode) | TypeScript | MIT | +1,875 |
| 31 | [`clash-verge-rev/clash-verge-rev`](https://github.com/clash-verge-rev/clash-verge-rev) | Rust | GPL-3.0 | +1,831 |
| 32 | [`msitarzewski/agency-agents`](https://github.com/msitarzewski/agency-agents) | Shell | MIT | +1,816 |
| 33 | [`cloudflare/security-audit-skill`](https://github.com/cloudflare/security-audit-skill) | JavaScript | MIT | +1,808 |
| 34 | [`mvanhorn/last30days-skill`](https://github.com/mvanhorn/last30days-skill) | Python | MIT | +1,759 |
| 35 | [`farion1231/cc-switch`](https://github.com/farion1231/cc-switch) | Rust | MIT | +1,732 |
| 36 | [`Alishahryar1/free-claude-code`](https://github.com/Alishahryar1/free-claude-code) | Python | Other | +1,723 |
| 37 | [`emilkowalski/skills`](https://github.com/emilkowalski/skills) | Markdown | MIT | +1,686 |
| 38 | [`yt-dlp/yt-dlp`](https://github.com/yt-dlp/yt-dlp) | Python | Unlicense | +1,592 |
| 39 | [`dataelement/dsh-desktop`](https://github.com/dataelement/dsh-desktop) | TypeScript | MIT | +1,583 |
| 40 | [`521xueweihan/HelloGitHub`](https://github.com/521xueweihan/HelloGitHub) | Python | — | +1,551 |
| 41 | [`paperclipai/paperclip`](https://github.com/paperclipai/paperclip) | TypeScript | MIT | +1,533 |
| 42 | [`HKUDS/CLI-Anything`](https://github.com/HKUDS/CLI-Anything) | Python | Apache-2.0 | +1,496 |
| 43 | [`Nutlope/hallmark`](https://github.com/Nutlope/hallmark) | CSS | MIT | +1,477 |
| 44 | [`yikart/AiToEarn`](https://github.com/yikart/AiToEarn) | TypeScript | MIT | +1,416 |
| 45 | [`0x4m4/hexstrike-ai`](https://github.com/0x4m4/hexstrike-ai) | Python | MIT | +1,378 |
| 46 | [`koala73/worldmonitor`](https://github.com/koala73/worldmonitor) | TypeScript | AGPL-3.0 | +1,355 |
| 47 | [`microsoft/markitdown`](https://github.com/microsoft/markitdown) | Python | MIT | +1,340 |
| 48 | [`ahujasid/blender-mcp`](https://github.com/ahujasid/mcp-for-blender) | Python | MIT | +1,304 |
| 49 | [`AlexsJones/llmfit`](https://github.com/AlexsJones/llmfit) | Rust | MIT | +1,303 |
| 50 | [`KeygraphHQ/shannon`](https://github.com/KeygraphHQ/shannon) | TypeScript | AGPL-3.0 | +1,298 |

> 榜单每天都在动，这里只是上周的切片。想看实时数据，直接上 <a href="https://git.ldquanyi.cn/" target="_blank" rel="noopener"><b>git.ldquanyi.cn</b></a>；历史各期明细见文末 [排名文档索引](#八排名文档索引)。
## 四、快速开始

```bash
git clone https://github.com/ai-xiaosi/githubStar-rank.git
cd githubStar-rank
cp .env.example .env          # 填 GH_GITHUB_TOKEN（可选）、GH_ADMIN_PASSWORD
docker compose up -d          # 起 PostgreSQL + API；首次启动自动建表
# 浏览器打开 http://127.0.0.1:9951/
```

第一次启动只会建好**表结构 + 配置**（仓库主数据与 star 历史体积数百 MB，超出 GitHub 单文件上限，不适合放进 git）。要看到数据，两条路：

1. **自己采集（推荐）**：配好 Token 后，在「采集与调度」页依次跑「补全详情 → 采集 star 历史 → 生成快照」；
2. **导入自己的数据包**：在已有数据的库上用 `server/tools/export_sql.py` 导出（支持分片），放回 `docs/sql/` 后重启即自动导入。

> 📘 **安装部署 / 初始化数据 / 验证 / 备份 / 多实例 / 排错的完整说明** → [`docs/安装部署与初始化数据.md`](docs/安装部署与初始化数据.md)
>
> 其他文档：架构与表结构 [`docs/系统设计.md`](docs/系统设计.md) ｜ 数据来源 [`docs/数据来源与采集详解.md`](docs/数据来源与采集详解.md) ｜ 缓存策略 [`docs/性能优化与缓存策略.md`](docs/性能优化与缓存策略.md) ｜ Token 申请 [`docs/GitHub-Token-指南.md`](docs/GitHub-Token-指南.md) ｜ SQL 资料包 [`docs/sql/README.md`](docs/sql/README.md)

**技术栈**：`FastAPI` · `PostgreSQL 15` · `Docker Compose` · `Vue 3`（零构建） · `ECharts`

---

## 五、核心能力

| 能力 | 说明 |
|---|---|
| **四维榜单** | 日榜 / 周榜 / 月榜按 star **增量**，总榜按 star **总量**；结果冻结成快照，历史可回看 |
| **真实增量口径** | 增量取自 GitHub 官方 stargazers 历史，而不是本地两次快照相减（后者会把「首次入库」误判成暴涨） |
| **star 历史同步** | 每轮 1000 仓、多线程、全局限速感知、断点续采；仓库改名按 `github_id` 自动归并 |
| **AI 中文概要** | 用你自己配置的模型把英文 README 提炼成 120–250 字中文介绍，一次性生成、不重复消耗 token |
| **关注提醒** | 给指定项目设阈值（如「周涨 500 star」），命中落事件表并可在大屏查看 |
| **历史快照** | 每期榜单冻结入库，昨天的榜就是昨天的榜，不会被新数据改写 |
| **自托管 & 脱敏** | 数据全在自己库；Token / 密钥只存在于环境变量与本地文件，接口只返回 `has_key` 布尔 |

---

## 六、关键词

> 便于站内检索与搜索引擎命中：

**榜单 / 排行榜**：GitHub 排行榜 · GitHub 榜单 · GitHub 周榜 · GitHub 日榜 · GitHub 月榜 · 每周榜单 · 总榜 · 趋势榜 · 飙升榜 · 涨星榜 · star 增长榜 · star 排行 · 开源项目排名 · 项目热度排行 · 榜单快照 · 历史榜单 · 查榜 · 翻榜

**新兴项目 / 发现**：GitHub 新兴项目 · GitHub 新项目 · GitHub 热门项目 · GitHub 趋势项目 · 飙升项目 · 涨星最快 · 一周涨星最多 · 开源项目发现 · 项目监控 · GitHub Trending 中文版 · Trending 替代 · star-history 替代 · 开源项目雷达

**筛选 / 查询**：GitHub 筛选 · GitHub 高级筛选 · 按语言筛选项目 · 按协议筛选项目 · 按 star 筛选 · 关键词搜索项目 · 编程语言项目排行 · 开源协议分布 · 条件查询榜单 · 指定周期榜单

**数据 / 技术**：star 历史 · star 曲线 · star 趋势 · 仓库增长曲线 · 项目数据大屏 · 数据看板 · 自托管 · FastAPI · PostgreSQL · Docker 部署 · 数据采集 · 限速 · 断点续采 · AI 中文概要 · 项目增长分析

**运维 / 排查**：部署排查 · 榜单没数据 · 容器健康检查 · 数据初始化 · 数据库备份恢复 · 采集任务失败 · Token 额度 · rate limit · 反向代理部署

**中文 / AI**：中文周榜 · 中文飙升榜 · 中文榜单 · 中文排行榜 · 中文 GitHub 榜 · 中文项目介绍 · AI 中文概要 · 中文开源项目推荐 · GitHub 中文榜单 · 全中文榜单 · 不用再猜项目是干嘛的

---

## 七、目录速览

```
githubStar-rank/
├── docker-compose.yml          # 一键编排：PostgreSQL + FastAPI
├── .env.example                # 环境变量模板
├── restart.sh                  # 秒级重启 api
├── deploy/initdb/00-init.sh    # 首次启动：建表 + 导入 docs/sql
├── docs/                       # 文档 + SQL 资料包 + 界面截图
├── scripts/                    # SQL 导入 / 多实例脚本
├── rank-docs/                  # 排名文档（周排名/日榜/月榜）
└── server/                     # app(后端) · web(前端) · tools(工具) · data(运行时配置)
```

分层铁律：**Controller 不写 SQL，Service 不碰 HTTP。**

> 📊 **排名文档**：`rank-docs/` 目录包含周排名、日榜、月榜文档，可通过 [README](rank-docs/README.md) 快速跳转。

---

## 八、排名文档索引

> 历史各期榜单已归档到 [`rank-docs/`](rank-docs/README.md)，每期一份 Top100 明细（排名 / 仓库 / Star / 新增）。下表是全部归档的直接入口 —— 想横向对比某几周涨势，从这里点进去看原始表。

### 周榜（每周一更新，最新在前）

- [2026-W52](rank-docs/week/2026-W52.md)
- [2026-W51](rank-docs/week/2026-W51.md)
- [2026-W50](rank-docs/week/2026-W50.md)
- [2026-W49](rank-docs/week/2026-W49.md)
- [2026-W48](rank-docs/week/2026-W48.md)
- [2026-W47](rank-docs/week/2026-W47.md)
- [2026-W46](rank-docs/week/2026-W46.md)
- [2026-W45](rank-docs/week/2026-W45.md)
- [2026-W44](rank-docs/week/2026-W44.md)
- [2026-W43](rank-docs/week/2026-W43.md)
- [2026-W42](rank-docs/week/2026-W42.md)
- [2026-W41](rank-docs/week/2026-W41.md)
- [2026-W40](rank-docs/week/2026-W40.md)
- [2026-W24](rank-docs/week/2026-W24.md)
### 日榜

- [2026-11-14](rank-docs/day/2026-11-14.md)
- [2026-11-13](rank-docs/day/2026-11-13.md)
- [2026-11-12](rank-docs/day/2026-11-12.md)
- [2026-11-11](rank-docs/day/2026-11-11.md)
- [2026-11-10](rank-docs/day/2026-11-10.md)
- [2026-11-09](rank-docs/day/2026-11-09.md)
- [2026-11-08](rank-docs/day/2026-11-08.md)

### 月榜

- [2026-09](rank-docs/month/2026-09.md)
- [2026-08](rank-docs/month/2026-08.md)
- [2026-07](rank-docs/month/2026-07.md)
