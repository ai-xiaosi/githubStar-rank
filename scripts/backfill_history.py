#!/usr/bin/env python3
"""固定脚本：强制对历史池内全部仓库做一次 star 历史采集。

为什么需要它
------------
`gh_repo_star_daily` 依赖 `history_collector` 写 daily 明细。调度器里的
`collect_history` 任务有两道闸门会让补采静默失效：

1. **节流**：`_collect_history()` 用 `job_service.last_run_at('collect_history')`
   判断「距上次是否满 1 天」。而 `last_run_at` = `max(started_at)`，**不过滤
   skipped 记录** —— 每小时触发一次、每次判「未到 1 天」跳过、跳过又写一条
   日志把时钟拨前，于是永远攒不满 1 天，数据永久冻结。
2. **refresh_after_days 门槛**：采集失败（如 token 401）时 `collect_one` 仍会
   `UPDATE gh_repo SET history_synced_at = now()` 并算作成功，导致后续
   `candidates_for_history(refresh_after_days=1)` 认为这些仓「刚同步过」而跳过。

所以本脚本用 `refresh_after_days=0, only_missing=False` 强制全量重拉，绕开第 2 道
闸门；且由人手动触发，绕开第 1 道闸门。

用法（**必须在容器内跑**，因为要 import app 包）
-----------------------------------------------
宿主机执行：

    cd ~/nas_4t/codex_project/githubstar-9952
    bash scripts/backfill-history.sh            # 默认 9951（dev）
    bash scripts/backfill-history.sh 9952       # 指定实例

判定成功的唯一标准：跑完 `max(stat_date)` 变成今天。

不要用它替代修根因
------------------
本脚本是「数据救急」。真正的长期修复是在 `job_service.last_run_at()` 里加
`AND COALESCE(stats->>'skipped','false') <> 'true'`，让 skipped 不拨动节流时钟。
"""
from __future__ import annotations

import sys
import time

from app import db
from app.collectors import history_collector

CHUNK = 1000
CONCURRENCY = 4
MAX_ROUNDS = 5


def main() -> int:
    tok_ok = _check_token()
    if not tok_ok:
        print("[abort] GitHub Token 无效（/user 返回非 200），采集必然空转，先换 token。",
              flush=True)
        return 2

    t0 = time.time()
    before = db.query_scalar("SELECT max(stat_date) FROM gh_repo_star_daily")
    pool = db.query_scalar("SELECT count(*) FROM gh_repo WHERE in_history_pool")
    print(f"[start] 池内仓数={pool} max(stat_date)={before} concurrency={CONCURRENCY}",
          flush=True)

    total = {"ok": 0, "failed": 0, "total": 0}
    for i in range(MAX_ROUNDS):
        r = history_collector.collect_history(
            limit=CHUNK, concurrency=CONCURRENCY, refresh_after_days=0,
            only_missing=False,
        )
        print(f"[round {i + 1}] ok={r['ok']} failed={r['failed']} total={r['total']} "
              f"errors={r['errors'][:2]} elapsed={time.time() - t0:.0f}s", flush=True)
        for k in total:
            total[k] += r.get(k, 0)
        if r["total"] < CHUNK:
            break

    after = db.query_scalar("SELECT max(stat_date) FROM gh_repo_star_daily")
    print(f"[done] {total} 用时 {time.time() - t0:.0f}s", flush=True)
    print(f"[result] max(stat_date): {before} -> {after}", flush=True)

    if after and before and str(after) <= str(before):
        print("[warn] 数据日期没有前进 —— 检查 token 权限与 stargazers/history 返回。",
              flush=True)
        return 3
    print("[ok] 数据已推进。", flush=True)
    return 0


def _check_token() -> bool:
    """先用 /user 探一次，避免拿失效 token 空跑 2000 个仓。"""
    try:
        from app import config as cfg
        from app.collectors import github_client
        if not cfg.has_github_token():
            print("[abort] 未配置 GH_GITHUB_TOKEN。", flush=True)
            return False
        code, _data, _h = github_client.get_client().raw_full("GET", "/user")
        print(f"[token] /user -> HTTP {code}", flush=True)
        return code == 200
    except Exception as exc:  # noqa: BLE001
        print(f"[token] 校验异常: {exc}", flush=True)
        return False


if __name__ == "__main__":
    sys.exit(main())
