#!/usr/bin/env bash
# 固定脚本 · GitHub 飙升雷达 star 历史强制补采
#
#   bash scripts/backfill-history.sh          # 默认 9951（dev，线上演示实例）
#   bash scripts/backfill-history.sh 9952     # 指定实例
#
# 做的事：把 scripts/backfill_history.py 拷进容器 → 用容器内的 python 跑完 →
# 回读 max(stat_date) 判定是否真的推进。
# 为什么这么绕：脚本 import app 包，只能在不容器内跑；而容器重建会清空 /tmp，
# 所以每次从宿主机这份**受版本管理**的源文件拷贝，而不是留一份在容器里。
set -euo pipefail

ENV_NAME="${1:-9951}"
CONTAINER="ghradar-api-${ENV_NAME}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="${HERE}/backfill_history.py"
DB_CONTAINER="ghradar-db-${ENV_NAME}"

[[ -f "$SRC" ]] || { echo "找不到源文件: $SRC" >&2; exit 1; }
docker inspect "$CONTAINER" >/dev/null 2>&1 \
  || { echo "容器不存在: $CONTAINER" >&2; exit 1; }

echo "==> 实例 ${ENV_NAME} / 容器 ${CONTAINER}"
echo "==> 拷贝脚本并执行（预计 5~10 分钟，1980 个仓）"

docker cp "$SRC" "${CONTAINER}:/tmp/backfill_history.py"
docker exec -i "${CONTAINER}" sh -c \
  'cd /app && PYTHONPATH=/app python3 /tmp/backfill_history.py'
RC=$?

echo "==> 回读数据库确认"
docker exec "$DB_CONTAINER" psql -U postgres -d github -tA \
  -c "SELECT 'max(stat_date)=' || max(stat_date) FROM gh_repo_star_daily"
docker exec "$DB_CONTAINER" psql -U postgres -d github -tA \
  -c "SELECT stat_date || ' -> ' || count(*) FROM gh_repo_star_daily
      WHERE stat_date >= CURRENT_DATE - 7 GROUP BY stat_date ORDER BY stat_date"

exit $RC
