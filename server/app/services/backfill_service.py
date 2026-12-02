"""缺口补齐服务:详情 / README / AI 概要 缺口循环补齐。

对应手册《04 · 后端服务层逻辑》9. backfill_service。
"""
import logging
from typing import Optional

from .. import config as cfg
from .. import db
from ..utils import as_int
from . import job_service

log = logging.getLogger("ghradar.backfill")


def gaps() -> dict:
    """缺口统计只算业务仓库（stars>=50，榜单/页面实际展示的范围）。

    全库 72 万条是索引池，永远不会去补详情/README，把它们计入缺口会得出
    「缺口 67 万」这种无意义数字（2026-12-03 修正）。
    """
    b = "stars >= 50 AND "
    return {
        "detail": db.query_scalar(f"SELECT count(*) FROM gh_repo WHERE {b}detail_synced_at IS NULL") or 0,
        "readme": db.query_scalar(f"SELECT count(*) FROM gh_repo WHERE {b}readme_synced_at IS NULL") or 0,
        "ai": db.query_scalar(f"SELECT count(*) FROM gh_repo WHERE {b}COALESCE(ai_summary,'') = '' "
                              "AND COALESCE(ai_summary_tries,0) < 3") or 0,
        "hist_empty": db.query_scalar(f"SELECT count(*) FROM gh_repo WHERE {b}history_synced_at IS NULL") or 0,
    }


def is_complete() -> bool:
    g = gaps()
    return g["detail"] == 0 and g["readme"] == 0 and g["ai"] == 0


def run_round(detail_limit: int = 100, readme_limit: int = 400, ai_group: int = 15,
              ai_limit: int = 300, ai_concurrency: int = 10) -> dict:
    """一轮顺序补:README → 详情 → AI 概要（star 历史由每日采集任务统一负责，
    这里不再重复拉，避免出现第二套 refresh 窗口）。"""
    from ..collectors import readme_collector, repo_collector
    from . import llm_service
    # 没配 token → 补全整体跳过(详情/历史都依赖 GitHub API); 页面数据不受影响
    if not cfg.has_github_token():
        return {"skipped": True, "reason": "未配置 GitHub Token", "gaps": gaps()}
    out = {}
    try:
        out["readme"] = readme_collector.collect_readmes(limit=readme_limit)
    except Exception as e:  # noqa: BLE001
        out["readme"] = {"error": str(e)}
    try:
        out["detail"] = repo_collector.collect_details(limit=detail_limit, only_missing=True,
                                                       concurrency=6, with_contributors=True,
                                                       with_release=True)
    except Exception as e:  # noqa: BLE001
        out["detail"] = {"error": str(e)}
    try:
        out["ai"] = llm_service.run_task("repo_ai_summary", limit=ai_limit, group_size=ai_group,
                                         concurrency=ai_concurrency, allow_overwrite=False)
    except Exception as e:  # noqa: BLE001
        out["ai"] = {"error": str(e)}
    out["gaps"] = gaps()
    return out


def run_until_complete(max_rounds: int = 20, **kw) -> dict:
    rounds = 0
    with job_service.job("backfill", trigger="manual") as box:
        while rounds < max_rounds and not is_complete():
            rounds += 1
            log.info("缺口补齐第 %s 轮", rounds)
            run_round(**kw)
        box["result"] = {"ok": rounds, "failed": 0, "total": rounds, "stats": {"gaps": gaps()}}
    return {"rounds": rounds, "gaps": gaps()}


def run_ai_until_complete(ai_group: int = 15, ai_concurrency: int = 10, ai_limit: int = 300,
                          max_rounds: int = 20) -> dict:
    from . import llm_service
    rounds = 0
    while rounds < max_rounds and gaps()["ai"] > 0:
        rounds += 1
        llm_service.run_task("repo_ai_summary", limit=ai_limit, group_size=ai_group,
                             concurrency=ai_concurrency, allow_overwrite=False)
    return {"rounds": rounds, "gaps": gaps()}
