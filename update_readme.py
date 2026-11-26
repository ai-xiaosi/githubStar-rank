import os

# 读取现有的README.md
with open('README.md', 'r', encoding='utf-8') as f:
    content = f.read()

# 在目录速览部分添加rank-docs
old_dir_structure = """## 七、目录速览

```
githubStar-rank/
├── docker-compose.yml          # 一键编排：PostgreSQL + FastAPI
├── .env.example                # 环境变量模板
├── restart.sh                  # 秒级重启 api
├── deploy/initdb/00-init.sh    # 首次启动：建表 + 导入 docs/sql
├── docs/                       # 文档 + SQL 资料包 + 界面截图
├── scripts/                    # SQL 导入 / 多实例脚本
└── server/                     # app(后端) · web(前端) · tools(工具) · data(运行时配置)
```"""

new_dir_structure = """## 七、目录速览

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
```"""

content = content.replace(old_dir_structure, new_dir_structure)

# 在README中添加rank-docs说明
rank_docs_section = """
> 📊 **排名文档**：`rank-docs/` 目录包含周排名、日榜、月榜文档，可通过 [README](rank-docs/README.md) 快速跳转。\n"""

# 在"七、目录速览"之后添加rank-docs说明
content = content.replace(
    "分层铁律：**Controller 不写 SQL，Service 不碰 HTTP。**",
    f"分层铁律：**Controller 不写 SQL，Service 不碰 HTTP。**\n{rank_docs_section}"
)

with open('README.md', 'w', encoding='utf-8') as f:
    f.write(content)

print("README.md 已更新")
