"""系统 / 采集 / 调度接口(prefix /api/system)。

对应手册《03 · 后端 API 接口》1. system.py。
"""
import logging
import threading
from typing import Optional

from fastapi import APIRouter, Query

from .. import config as cfg
from .. import db
from ..collectors import github_client
from ..services import backfill_service, job_service, refresh_service, repo_service, scheduler
from ..utils import as_int, fail, ok
from .. import cache
from .. import anti_scrape
from .. import runtime_config
from . import schemas as S

log = logging.getLogger("ghradar.api.system")
router = APIRouter(prefix="/api/system", tags=["system"])

# 后台线程 + 单例标志防重入
_bg_lock = threading.Lock()
_bg_running: set[str] = set()


def _spawn_bg(name: str, fn, *args, **kwargs) -> dict:
    with _bg_lock:
        if name in _bg_running:
            return {"ok": False, "message": f"{name} 正在运行中,请稍候"}
        _bg_running.add(name)

    def wrap() -> None:
        try:
            fn(*args, **kwargs)
        except Exception:  # noqa: BLE001
            log.error("后台任务 %s 失败", name, exc_info=True)
        finally:
            with _bg_lock:
                _bg_running.discard(name)
            # 后台任务结束 → 清一次页面查询缓存，并立刻重建（数据拉新完触发一次更新）
            try:
                cache.invalidate()
                from ..services import warm_service
                warm_service.request_warm(reason=f"bg:{name}")
            except Exception:  # noqa: BLE001
                pass

    threading.Thread(target=wrap, name=f"bg-{name}", daemon=True).start()
    return {"ok": True, "message": f"{name} 已在后台启动"}


@router.get("/health")
def health():
    h = db.health()
    return ok({
        "db": h,
        "database": h.get("database"),
        "server_version": h.get("version"),
        "timezone": h.get("timezone"),
        "web_dir_exists": cfg.WEB_DIR.exists(),
        "scheduler": cfg.SCHEDULER_ENABLED,
        # 是否配置了 GitHub Token: 前端顶栏据此提示「未配置 token, 同步任务已暂停」。
        # 只回布尔, 绝不回传 token 本身。
        "token_configured": cfg.has_github_token(),
    })


@router.get("/config")
def get_config():
    return ok(cfg.as_dict())


@router.get("/settings")
def list_settings():
    return ok(db.query_all("SELECT key, value, description, updated_at FROM gh_app_setting ORDER BY key"))


@router.post("/settings")
def update_setting(req: S.SettingReq):
    try:
        rows = db.execute("""
            INSERT INTO gh_app_setting (key, value, updated_at) VALUES (%s, %s, now())
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()
            RETURNING *
        """, [req.key, db.Json(req.value)], returning=True)
        # 改反爬 / 调试开关后立即生效（跳过设置读取的 TTL）
        if req.key.startswith("anti_scrape."):
            anti_scrape.clear_settings_cache()
        if req.key.startswith("debug."):
            runtime_config.clear()
        return ok(rows[0] if rows else None)
    except Exception as e:  # noqa: BLE001
        return fail(str(e))


@router.get("/collect/overview")
def collect_overview():
    """采集与调度页顶部概览：全池规模 / 今日同步覆盖 / 中文概要覆盖 / 最近一周榜。"""
    meaningful = ("stars >= 50 AND COALESCE(repo_pushed_at, repo_updated_at, "
                  "repo_created_at, first_seen_at) >= now() - make_interval(days => %d)"
                  % cfg.DEFAULT_MAX_AGE_DAYS)
    ai = db.query_one(
        "SELECT count(*) AS total, count(*) FILTER (WHERE COALESCE(ai_summary,'') <> '') AS done "
        f"FROM gh_repo WHERE {meaningful}") or {}
    pool = db.query_scalar("SELECT count(*) FROM gh_repo WHERE in_history_pool") or 0
    synced = db.query_scalar("SELECT count(*) FROM gh_repo WHERE in_history_pool "
                             "AND history_synced_at >= date_trunc('day', now())") or 0
    detail_missing = db.query_scalar("SELECT count(*) FROM gh_repo "
                                     "WHERE stars >= 50 AND detail_synced_at IS NULL") or 0
    last_day = db.query_scalar("SELECT max(stat_date) FROM gh_repo_star_daily")
    week = db.query_one(
        "SELECT period_key, count(*) AS rows, COALESCE(sum(gain), 0) AS gain "
        "FROM gh_rank_snapshot WHERE period_type = 'week' AND metric = 'gain' "
        "GROUP BY period_key ORDER BY period_key DESC LIMIT 1") or {}
    return ok({
        "pool_total": pool,
        "pool_synced_today": synced,
        "history_last_date": str(last_day) if last_day else None,
        "ai_total": ai.get("total") or 0,
        "ai_done": ai.get("done") or 0,
        "detail_missing": detail_missing,
        "week_key": week.get("period_key"),
        "week_rows": week.get("rows") or 0,
        "week_gain": int(week.get("gain") or 0),
        "token_configured": cfg.has_github_token(),
    })


@router.get("/jobs")
def jobs():
    return ok(scheduler.scheduler.status())


@router.post("/jobs/{name}/run")
def run_job(name: str):
    return ok(scheduler.scheduler.run_task_now(name))


@router.get("/logs")
def logs(limit: int = Query(50)):
    return ok(job_service.recent(limit))


@router.get("/rate-limit")
def rate_limit():
    cli = github_client.get_client()
    snap = cli.rate_limit() or github_client.RATE.snapshot()
    return ok({"remaining": snap.get("remaining"), "limit": snap.get("limit"),
               "reset": snap.get("reset") or snap.get("reset_at"),
               "token_configured": bool(cfg.GITHUB_TOKEN)})


@router.post("/collect/details")
def collect_details(req: S.DetailReq):
    from ..collectors import repo_collector
    try:
        with job_service.job("collect_details", threads=req.concurrency) as box:
            res = repo_collector.collect_details(req.limit, req.ids, req.only_missing,
                                                 req.concurrency, req.with_readme,
                                                 req.with_contributors, req.with_release)
            box["result"] = res
        return ok(res)
    except Exception as e:  # noqa: BLE001
        return fail(str(e))


@router.get("/backfill/gaps")
def backfill_gaps():
    return ok({"gaps": backfill_service.gaps()})


@router.post("/refresh")
def refresh(req: S.RefreshReq):
    return ok(_spawn_bg("refresh", refresh_service.run_refresh, req.star_limit, req.full_history,
                        req.harvest, req.min_stars, req.max_age_days, req.backfill,
                        req.ai_group, req.ai_concurrency))


@router.post("/backfill")
def backfill(full: bool = Query(False), ai_group: int = Query(15),
             ai_concurrency: int = Query(10)):
    if full:
        return ok(_spawn_bg("backfill", backfill_service.run_until_complete,
                            20, 100, 400, ai_group, 300, ai_concurrency))
    return ok(_spawn_bg("backfill_round", backfill_service.run_round,
                        100, 400, ai_group, 300, ai_concurrency))


@router.post("/cache/invalidate")
def invalidate_cache(pattern: Optional[str] = Query(None, description="可选模式: 清含此子串的键, 缺省=全清")):
    """手动使缓存失效。数据采集/rollup 后自动调用; 此端点用于管理员手动清缓存。"""
    n = cache.invalidate(pattern)
    return ok({"cleared": n, "remaining": cache.size()})


# ---------------- 每小时预热 / 荣誉字段（2026-11-11 用户要求） ----------------
@router.post("/warm")
def warm_now(background: bool = Query(True)):
    """手动触发一次缓存预热（大屏/总榜/各周周榜/周期列表）。"""
    from ..services import warm_service
    if not background:
        return ok(warm_service.warm_all(reason="manual"))
    return ok(warm_service.request_warm(reason="manual", throttle=0))


# ---------------- 调试开关（2026-10 用户要求：便于开发，不仅生产性能） ----------------
@router.get("/debug/status")
def debug_status():
    """一眼看清当前生效的开关 + 缓存运行状况（开发排查用）。

    - `flags`：每一层优化的当前开关（缓存/限流/压缩/304/静态缓存/调试头）
    - `cache`：条目数、命中/未命中/直通次数、命中率
    - `ttl`：默认视图与带条件查询的两档 TTL
    - `rate_limit`：同接口 / 全局限额
    """
    return ok({
        "flags": runtime_config.snapshot(),
        "flag_descriptions": runtime_config.DESCRIPTIONS,
        "cache": cache.stats(),
        "ttl": {"default": cfg.CACHE_TTL_DEFAULT, "conditional": cfg.CACHE_TTL_COND},
        "rate_limit": {"enabled": cfg.RATE_LIMIT_ENABLED,
                       "same_path_per_sec": cfg.RATE_LIMIT_PATH_PER_SEC,
                       "all_paths_per_sec": cfg.RATE_LIMIT_GLOBAL_PER_SEC},
    })


@router.get("/counts")
@cache.cached()
def counts():
    return ok(repo_service.counts())
