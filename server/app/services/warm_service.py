"""每小时缓存预热服务（2026-11-11 用户要求）。

用户逐字口径：
    「我的数据不需要刷新，每小时缓存下最新的，首页大屏可以这么处理」
    「点击每周数据的数据切换，总榜和各周的周榜拓展帮我缓存，走每小时的缓存」
    「数据全部拉新更新完，触发一次更新」
    「榜单查询，默认总榜，周榜，倒序分页也走缓存」

做法：**向自己发真实 HTTP 请求**（127.0.0.1:PORT），让 `@cache.cached()` 自然把结果
写进内存缓存 —— 缓存 key 与真实访客完全一致，不需要猜参数序列化方式。

触发点：
1. 调度器任务 `warm_cache`（每 `GH_CACHE_WARM_INTERVAL_S` 秒，默认 3600）；
2. 任何采集/计算任务收尾（`scheduler._spawn` / `job_service.job` / `_spawn_bg`）
   —— 清缓存后立刻重建，即「数据拉新完触发一次更新」；
3. 管理员手动 `POST /api/system/warm`。
"""
import json
import logging
import threading
import time
import urllib.parse
import urllib.request
from typing import Optional

from .. import cache
from .. import config as cfg

log = logging.getLogger("ghradar.warm")

_LOCK = threading.Lock()
_STATE: dict = {"running": False, "at": 0.0, "reason": "", "last": {}, "last_elapsed_ms": 0}
_THROTTLE_S = 45.0          # 采集任务密集收尾时，45 秒内不重复预热


def _base_url() -> str:
    host = "127.0.0.1"
    return f"http://{host}:{int(cfg.PORT)}"


def _fetch(path: str, timeout: Optional[int] = None) -> dict:
    """内部 GET（带 X-Cache-Warm 头，中间件据此豁免 IP 限流）。"""
    url = _base_url() + path
    req = urllib.request.Request(url, headers={
        "X-Cache-Warm": "1", "User-Agent": "ghradar-warmer/1.0",
        "Accept-Encoding": "gzip",
    })
    started = time.time()
    with urllib.request.urlopen(req, timeout=timeout or cfg.CACHE_WARM_TIMEOUT_S) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            import gzip
            raw = gzip.decompress(raw)
    took = int((time.time() - started) * 1000)
    try:
        body = json.loads(raw.decode("utf-8"))
        ok = body.get("code") == 0
        n = len((body.get("data") or {}).get("items") or []) if isinstance(body.get("data"), dict) else 0
    except Exception:  # noqa: BLE001
        ok, n = False, 0
    return {"path": path, "ms": took, "ok": ok, "items": n}


def _weeks(limit: int) -> list[str]:
    """最近 N 个有数据的周（用于逐周预热周榜缓存）。"""
    from .. import db
    rows = db.query_all(
        "SELECT DISTINCT week_start FROM gh_repo_star_weekly "
        "ORDER BY week_start DESC LIMIT %s", [max(1, limit)])
    out = []
    for r in rows:
        import datetime as dt
        ws = r["week_start"]
        if isinstance(ws, str):
            ws = dt.date.fromisoformat(ws[:10])
        iso = ws.isocalendar()
        out.append(f"{iso[0]}-W{iso[1]:02d}")
    return out


def build_paths() -> list[str]:
    """本次预热要打的全部路径（与前端实际请求参数保持一致）。"""
    pages = max(1, int(cfg.CACHE_WARM_PAGES))
    weeks = _weeks(int(cfg.CACHE_WARM_WEEKS))
    paths: list[str] = []

    # ① 首页大屏聚合（含「过滤知名」两种口径 + 当年/全部年份）
    paths += ["/api/stats/screen?exclude_major=false",
              "/api/stats/screen?exclude_major=true"]
    try:
        year = time.localtime().tm_year
        paths += [f"/api/stats/screen?exclude_major=false&year={year}",
                  f"/api/stats/screen?exclude_major=true&year={year}"]
    except Exception:  # noqa: BLE001
        pass
    paths.append("/api/stats/overview")

    # ② 总榜（首页大屏 + 榜单页默认视图，倒序分页前 N 页）
    for p in range(1, pages + 1):
        paths.append(f"/api/ranks?metric=total&page_size=100&min_stars=50"
                     f"&exclude_major=false&page={p}")
        paths.append(f"/api/ranks?period_type=week&metric=total&exclude_major=false"
                     f"&page={p}&page_size=100")

    # ③ 各周周榜（首页点柱子切换用的那套参数）
    for wk in weeks:
        for p in range(1, pages + 1):
            paths.append(f"/api/ranks?metric=gain&period_type=week&period_key={wk}"
                         f"&sort=gain&order=desc&min_stars=50&exclude_major=false&page={p}")

    # ④ 周期列表 / 语言选项（下拉框数据）
    paths.append("/api/ranks/periods?period_type=week&limit=60")
    paths.append("/api/ranks/stat-periods?limit=100")
    paths.append("/api/repos/meta/langs?min_stars=50&limit=60")
    return paths


def warm_all(reason: str = "manual") -> dict:
    """执行一次预热：重建荣誉名次索引 + 搜索索引 → 逐条打接口写缓存。"""
    if not cfg.CACHE_WARM_ENABLED:
        return {"skipped": True, "reason": "GH_CACHE_WARM_ENABLED=false"}
    with _LOCK:
        if _STATE["running"]:
            return {"skipped": True, "reason": "已有预热在进行中"}
        _STATE["running"] = True
    started = time.time()
    result: dict = {"reason": reason, "ok": 0, "failed": 0, "elapsed_ms": 0, "steps": {}}
    try:
        # 1) 荣誉：换周即回填；首次（一条荣誉都没有）直接触发
        try:
            from . import honor_service
            result["steps"]["honor"] = honor_service.refresh_if_due()
            result["steps"]["honor_index"] = honor_service.live_indexes(force=True).get("meta")
        except Exception as e:  # noqa: BLE001
            result["steps"]["honor"] = {"error": str(e)}
            log.warning("预热: 荣誉索引失败", exc_info=True)

        # 2) 搜索索引（基础信息仓库整体进内存）
        try:
            from . import search_service
            result["steps"]["search"] = search_service.build_index(force=True)
        except Exception as e:  # noqa: BLE001
            result["steps"]["search"] = {"error": str(e)}
            log.warning("预热: 搜索索引失败", exc_info=True)

        # 3) 逐条打接口 → 由 @cache.cached() 写进内存缓存
        paths = build_paths()
        slow = []
        for path in paths:
            try:
                r = _fetch(path)
                if r["ok"]:
                    result["ok"] += 1
                else:
                    result["failed"] += 1
                if r["ms"] > 3000:
                    slow.append(r)
            except Exception as e:  # noqa: BLE001
                result["failed"] += 1
                log.warning("预热请求失败 %s: %s", path, e)
        result["paths"] = len(paths)
        result["slow"] = slow[:6]
        result["cache_entries"] = cache.size()
    finally:
        result["elapsed_ms"] = int((time.time() - started) * 1000)
        _STATE.update({"running": False, "at": time.time(), "reason": reason,
                       "last": result, "last_elapsed_ms": result["elapsed_ms"]})
        try:
            cache.reset_stats()
        except Exception:  # noqa: BLE001
            pass
        log.info("缓存预热完成 reason=%s 成功 %s / 失败 %s, 耗时 %sms",
                 reason, result.get("ok"), result.get("failed"), result["elapsed_ms"])
    return result


def request_warm(reason: str = "job", throttle: Optional[float] = None) -> dict:
    """异步预热（去重 + 节流），供任务收尾调用，不阻塞任务本身。"""
    if not cfg.CACHE_WARM_ENABLED:
        return {"skipped": True}
    gap = _THROTTLE_S if throttle is None else float(throttle)
    if _STATE["running"]:
        return {"skipped": True, "reason": "running"}
    if _STATE["at"] and (time.time() - _STATE["at"]) < gap:
        return {"skipped": True, "reason": f"距上次预热不足 {int(gap)} 秒"}
    threading.Thread(target=warm_all, kwargs={"reason": reason},
                     name="cache-warm", daemon=True).start()
    return {"started": True, "reason": reason}


def status() -> dict:
    last = _STATE.get("last") or {}
    return {
        "enabled": cfg.CACHE_WARM_ENABLED,
        "running": _STATE["running"],
        "interval_s": cfg.CACHE_WARM_INTERVAL_S,
        "pages": cfg.CACHE_WARM_PAGES,
        "weeks": cfg.CACHE_WARM_WEEKS,
        "last_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(_STATE["at"])) if _STATE["at"] else None,
        "last_reason": _STATE.get("reason"),
        "last_elapsed_ms": _STATE.get("last_elapsed_ms"),
        "last_ok": last.get("ok"), "last_failed": last.get("failed"),
        "last_paths": last.get("paths"),
        "cache_entries": cache.size(),
        "next_in_s": (int(max(0, cfg.CACHE_WARM_INTERVAL_S - (time.time() - _STATE["at"])))
                      if _STATE["at"] else None),
    }
