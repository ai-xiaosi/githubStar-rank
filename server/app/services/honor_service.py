"""荣誉服务（2026-11-11 用户要求）。

口径（用户逐字）：
    「荣誉字段，展示当前总榜排名这个是实时，周榜过去的倒序，展示最好每行1-2个」
    「格式：总榜-top-10086；26年30周-top-21」
    「总榜 本周 本月是一直变化要实时渲染，月榜不入荣誉字段」
    「每周更新触发本周结束更新荣誉榜，第一次写直接触发，支持手动触发」

因此本模块只做两件事：

1. **实时名次索引**（`live_indexes`）：总榜 / 本周 / 本月 的名次按需现算，
   在内存里按预热周期（默认 1 小时）缓存，**绝不写库** —— 它们一直变。
2. **历史周榜荣誉落库**（`rebuild_weekly_honors`）：已封榜的周榜名次写进
   `gh_repo.honor_weeks`，格式 `26年30周-top-21,26年29周-top-15`（周次倒序）。

月榜不入荣誉字段（用户明确要求），只进 `items` 供页面按需展示。
"""
import logging
import threading
import time
from datetime import date, datetime
from typing import Iterable, Optional, Sequence

from .. import config as cfg
from .. import db
from ..utils import as_int

log = logging.getLogger("ghradar.honor")

_LOCK = threading.Lock()
_LIVE: dict = {"at": 0.0, "total": {}, "week": {}, "month": {}, "meta": {}}
_LIVE_TTL = 1800.0          # 名次索引最长存活 30 分钟（预热会主动刷新）
_HONOR_TTL = 1800.0
_HONOR_CACHE: dict = {"at": 0.0, "data": {}}


# ---------------------------------------------------------------- 周期工具
def week_label(period_key: str) -> str:
    """`2026-W30` → `26年30周`（用户要求的展示格式）。"""
    k = str(period_key or "").strip()
    if "-W" in k:
        y, w = k.split("-W")[:2]
        try:
            return f"{int(y) % 100}年{int(w)}周"
        except ValueError:
            return k
    return k


def _bounds(period_type: str) -> tuple[str, str]:
    """本周 / 本月的起止（本周到今天、本月到今天，与榜单窗口一致）。"""
    from .rank_service import period_bounds
    return period_bounds(period_type, None)


# ---------------------------------------------------------------- 实时名次
def _total_rank_map() -> dict:
    """总榜名次：与 `/api/ranks?metric=total` 同口径（star 门槛 + 3 年更新）。"""
    rows = db.query_all(
        "SELECT id, stars, full_name FROM gh_repo "
        "WHERE stars >= %s "
        "  AND COALESCE(repo_pushed_at, repo_updated_at, repo_created_at, first_seen_at) "
        "      >= now() - make_interval(days => %s) "
        "ORDER BY stars DESC, full_name ASC",
        [as_int(cfg.DEFAULT_MIN_STARS, 50), as_int(cfg.DEFAULT_MAX_AGE_DAYS, 1095)])
    return {r["id"]: i + 1 for i, r in enumerate(rows)}


def _period_rank_map(period_type: str) -> dict:
    """本周 / 本月名次：池内按区间 `SUM(delta_stars)` 倒序（与 gain 榜同口径）。"""
    start, end = _bounds(period_type)
    rows = db.query_all(
        "SELECT d.repo_id AS id, COALESCE(SUM(d.delta_stars), 0) AS gain "
        "FROM gh_repo_star_daily d JOIN gh_repo r ON r.id = d.repo_id "
        "WHERE d.stat_date BETWEEN %s AND %s "
        "  AND COALESCE(r.in_history_pool, FALSE) = TRUE "
        "  AND r.stars >= %s "
        "GROUP BY d.repo_id HAVING COALESCE(SUM(d.delta_stars), 0) > 0 "
        "ORDER BY gain DESC, d.repo_id ASC",
        [start, end, as_int(cfg.DEFAULT_MIN_STARS, 50)])
    return {r["id"]: i + 1 for i, r in enumerate(rows)}


def live_indexes(force: bool = False) -> dict:
    """总榜 / 本周 / 本月名次映射（内存缓存，不写库）。"""
    now = time.time()
    if not force and _LIVE.get("total") and (now - _LIVE["at"]) < _LIVE_TTL:
        return _LIVE
    with _LOCK:
        if not force and _LIVE.get("total") and (time.time() - _LIVE["at"]) < _LIVE_TTL:
            return _LIVE
        started = time.time()
        total = _total_rank_map()
        week = _period_rank_map("week")
        month = _period_rank_map("month")
        _LIVE.update({
            "at": time.time(), "total": total, "week": week, "month": month,
            "meta": {"built_in_ms": int((time.time() - started) * 1000),
                     "total_ranked": len(total), "week_ranked": len(week),
                     "month_ranked": len(month)},
        })
        log.info("荣誉实时名次索引已重建: 总榜 %s / 本周 %s / 本月 %s, 耗时 %sms",
                 len(total), len(week), len(month), _LIVE["meta"]["built_in_ms"])
        return _LIVE


def _live_rank(idx: dict, repo_id) -> Optional[int]:
    try:
        return idx.get(int(repo_id))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 荣誉组装
def parse_history(text: str) -> list[dict]:
    """`26年30周-top-21,26年29周-top-15` → [{label, rank, kind:'history'}]。"""
    out: list[dict] = []
    for part in str(text or "").split(","):
        part = part.strip()
        if not part or "-top-" not in part:
            continue
        label, _, rk = part.rpartition("-top-")
        try:
            rank = int(rk)
        except ValueError:
            continue
        out.append({"kind": "history", "label": label.strip(), "rank": rank,
                    "hot": rank <= as_int(cfg.HONOR_HOT_RANK, 200)})
    return out


def honor_for(repo_id, honor_weeks: str = "", idx: Optional[dict] = None,
              with_month: bool = True) -> dict:
    """给一行榜单数据组装荣誉：实时总榜/本周(/本月) + 历史周榜。

    返回 {"text": "总榜-top-123,本周-top-45,26年30周-top-21",
          "items": [...], "hot": bool}
    """
    idx = idx or live_indexes()
    items: list[dict] = []
    total_rank = _live_rank(idx.get("total") or {}, repo_id)
    if total_rank:
        items.append({"kind": "total", "label": "总榜", "rank": total_rank,
                      "hot": total_rank <= as_int(cfg.HONOR_HOT_RANK, 200), "live": True})
    week_rank = _live_rank(idx.get("week") or {}, repo_id)
    if week_rank:
        items.append({"kind": "week", "label": "本周", "rank": week_rank,
                      "hot": week_rank <= as_int(cfg.HONOR_HOT_RANK, 200), "live": True})
    month_rank = _live_rank(idx.get("month") or {}, repo_id)
    if with_month and month_rank:
        # 用户口径：月榜**不入荣誉字段**（不写库、不进 text），只作为悬浮明细展示
        items.append({"kind": "month", "label": "本月", "rank": month_rank,
                      "hot": month_rank <= as_int(cfg.HONOR_HOT_RANK, 200), "live": True})
    history = parse_history(honor_weeks)
    history.sort(key=lambda x: x["label"], reverse=True)      # 周次倒序（近的在前）
    text_parts = [f"{it['label']}-top-{it['rank']}"
                  for it in items if it["kind"] in ("total", "week")]
    text_parts += [f"{it['label']}-top-{it['rank']}" for it in history]
    return {
        "text": ",".join(text_parts),
        # 悬浮明细：实时三条 + 历史最多 7 条（前端「一行两个、最多 5 行」= 10 条）
        "items": items + history[:7],
        "hot": any(it.get("hot") for it in items),
        "history_total": len(history),
    }


def attach(rows: Sequence[dict], with_month: bool = True) -> None:
    """就地把荣誉注入榜单行（rows 必须含 id；honor_weeks 由 `r.*` 带出）。"""
    if not cfg.HONOR_ENABLED or not rows:
        return
    try:
        idx = live_indexes()
    except Exception:  # noqa: BLE001
        log.warning("荣誉索引不可用，跳过注入", exc_info=True)
        return
    for r in rows:
        try:
            r["honor"] = honor_for(r.get("id"), r.get("honor_weeks") or "", idx, with_month)
        except Exception:  # noqa: BLE001
            r["honor"] = {"text": "", "items": [], "hot": False, "history_total": 0}


# ---------------------------------------------------------------- 历史周榜落库
_MIN_WEEK_ROWS = 100      # 一周榜单不足该行数视为数据缺失，不采信其名次


def _closed_week_keys(limit: int) -> list[dict]:
    """已封榜（is_final）且已走完的周榜，按周次倒序。"""
    return db.query_all(
        "SELECT period_key, period_start, period_end, count(*) AS n "
        "FROM gh_rank_snapshot "
        "WHERE period_type = 'week' AND metric = 'gain' AND is_final = TRUE "
        "  AND period_end < CURRENT_DATE "
        "GROUP BY period_key, period_start, period_end "
        "HAVING count(*) >= %s ORDER BY period_end DESC LIMIT %s",
        [_MIN_WEEK_ROWS, max(1, as_int(limit, cfg.HONOR_WEEKS_BACK))])


def _setting(key: str, default=None):
    try:
        row = db.query_one("SELECT value FROM gh_app_setting WHERE key = %s", [key])
        if not row:
            return default
        v = row["value"]
        return v.get("v") if isinstance(v, dict) and "v" in v else v
    except Exception:  # noqa: BLE001
        return default


def _set_setting(key: str, value) -> None:
    try:
        db.execute(
            "INSERT INTO gh_app_setting (key, value, description, updated_at) "
            "VALUES (%s, %s, %s, now()) ON CONFLICT (key) DO UPDATE "
            "SET value = EXCLUDED.value, updated_at = now()",
            [key, db.Json(value), "荣誉字段回填状态（系统自动维护）"])
    except Exception:  # noqa: BLE001
        log.warning("写 honor 状态失败: %s", key, exc_info=True)


def rebuild_weekly_honors(weeks_back: Optional[int] = None, top_n: Optional[int] = None,
                          keep_n: Optional[int] = None, dry_run: bool = False) -> dict:
    """把已封周榜的名次写进 gh_repo.honor_weeks（幂等，可重复跑）。

    只 UPDATE 新增的 honor_weeks 列，不动任何既有列；无荣誉的仓把该列清空。
    """
    import psycopg2.extras as _extras
    weeks_back = max(1, as_int(weeks_back, cfg.HONOR_WEEKS_BACK))
    top_n = max(1, as_int(top_n, cfg.HONOR_TOP_N))
    keep_n = max(1, as_int(keep_n, cfg.HONOR_KEEP_N))

    weeks = _closed_week_keys(weeks_back)
    agg: dict[int, list[tuple[int, str]]] = {}
    scanned = 0
    for w in weeks:
        label = week_label(w["period_key"])
        rows = db.query_all(
            "SELECT repo_id, rank_no FROM gh_rank_snapshot "
            "WHERE period_type = 'week' AND metric = 'gain' AND period_key = %s "
            "  AND is_final = TRUE AND repo_id IS NOT NULL AND rank_no <= %s "
            "ORDER BY rank_no", [w["period_key"], top_n])
        scanned += len(rows)
        for r in rows:
            agg.setdefault(int(r["repo_id"]), []).append((as_int(r["rank_no"]), label))

    items: list[tuple[int, str]] = []
    for pid, pairs in agg.items():
        pairs.sort(key=lambda x: (x[0], x[1]))            # 名次最好的在前
        best = pairs[:keep_n]
        best.sort(key=lambda x: x[1], reverse=True)       # 展示按周次倒序
        items.append((pid, ",".join(f"{lab}-top-{rk}" for rk, lab in best)))

    out = {"weeks": [w["period_key"] for w in weeks], "repos_with_honor": len(items),
           "scanned_ranks": scanned, "updated": 0, "cleared": 0, "dry_run": dry_run}
    if dry_run:
        out["sample"] = [f"{pid}:{txt}" for pid, txt in items[:5]]
        return out

    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE tmp_honor (id bigint PRIMARY KEY, txt text) "
                        "ON COMMIT DROP")
            if items:
                _extras.execute_values(
                    cur, "INSERT INTO tmp_honor (id, txt) VALUES %s", items,
                    template="(%s::bigint, %s::text)", page_size=1000)
            cur.execute(
                "UPDATE gh_repo r SET honor_weeks = t.txt, honor_updated_at = now() "
                "FROM tmp_honor t WHERE r.id = t.id AND r.honor_weeks IS DISTINCT FROM t.txt")
            out["updated"] = cur.rowcount
            cur.execute(
                "UPDATE gh_repo SET honor_weeks = '', honor_updated_at = now() "
                "WHERE honor_weeks <> '' AND NOT EXISTS "
                "  (SELECT 1 FROM tmp_honor t WHERE t.id = gh_repo.id)")
            out["cleared"] = cur.rowcount
        conn.commit()

    if weeks:
        _set_setting("honor.last_week", weeks[0]["period_key"])
        _set_setting("honor.last_built_at", datetime.now().isoformat(timespec="seconds"))
    log.info("荣誉回填完成: %s 个仓, 更新 %s, 清空 %s, 覆盖周 %s",
             out["repos_with_honor"], out["updated"], out["cleared"], len(weeks))
    return out


def refresh_if_due(force: bool = False) -> dict:
    """每周更新触发一次；首次（库里一条荣誉都没有）直接触发。"""
    if not cfg.HONOR_ENABLED:
        return {"skipped": True, "reason": "GH_HONOR_ENABLED=false"}
    weeks = _closed_week_keys(1)
    if not weeks:
        return {"skipped": True, "reason": "库内暂无已封周榜"}
    latest = weeks[0]["period_key"]
    if not force:
        prev = _setting("honor.last_week")
        have = db.query_scalar("SELECT count(*) FROM gh_repo WHERE honor_weeks <> ''") or 0
        if prev == latest and have > 0:
            return {"skipped": True, "reason": f"{latest} 已回填且未换周",
                    "repos_with_honor": have}
    return rebuild_weekly_honors()


def status() -> dict:
    """荣誉字段现状（供调试接口 / 手动触发后核对）。"""
    idx = live_indexes()
    row = db.query_one(
        "SELECT count(*) FILTER (WHERE honor_weeks <> '') AS with_honor, "
        "       max(honor_updated_at) AS updated_at FROM gh_repo") or {}
    return {
        "enabled": cfg.HONOR_ENABLED,
        "repos_with_honor": as_int(row.get("with_honor")),
        "honor_updated_at": row.get("updated_at"),
        "last_week": _setting("honor.last_week"),
        "last_built_at": _setting("honor.last_built_at"),
        "live": idx.get("meta") or {},
        "hot_rank": cfg.HONOR_HOT_RANK,
        "keep_n": cfg.HONOR_KEEP_N,
        "top_n": cfg.HONOR_TOP_N,
    }



