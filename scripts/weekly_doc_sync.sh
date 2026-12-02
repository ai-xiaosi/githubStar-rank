#!/usr/bin/env bash
# 每周榜单文档同步（固定脚本）：生成最近两周周榜文档 -> 更新索引 -> 提交并推送 GitHub
# 由 ~/.config/systemd/user/ghradar-doc-sync.timer 每周触发；也可手动执行。
set -uo pipefail

ROOT="/home/zhuyq/nas_4t/codex_project/githubstar-rank"
LOG="$ROOT/backups/doc_sync.log"
PY="python3.12"

mkdir -p "$ROOT/backups"

# 单实例锁：上一轮没跑完时直接退出，不并发写 git
exec 9>"$ROOT/backups/.doc_sync.lock"
if ! flock -n 9; then
  echo "$(date '+%F %T') 已有实例在跑，跳过" >>"$LOG"
  exit 0
fi

{
  echo "===== $(date '+%F %T') 开始每周文档同步"
} >>"$LOG"

cd "$ROOT" || exit 1
"$PY" scripts/weekly_doc_sync.py >>"$LOG" 2>&1
rc=$?

echo "===== $(date '+%F %T') 结束 rc=$rc" >>"$LOG"
exit "$rc"
