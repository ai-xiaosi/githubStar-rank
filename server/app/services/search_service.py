"""关键字搜索（2026-11-11 用户要求）。

用户逐字口径：
    「触发关键字搜索支持分词，支持近义词，支持模糊匹配项目名、项目原文概要和中文
      ai 提取概要，如果数据库查询慢，可以把总榜的查询整个仓库缓存，不按照排行榜
      数据查询，查询整个的基础信息的仓库」

实现分三层：
1. **内存基础信息仓库**（`build_index`）：把 `gh_repo` 的检索字段一次性读进内存并
   归一化成小写 `blob`，随每小时预热重建 —— 搜索不再打排行榜/事实表。
2. **分词 + 近义词 + 模糊**：空格/标点切分 → 中文二元组兜底 → 近义词表扩展 →
   `difflib` 比率做项目名模糊匹配。
3. **SQL 兜底**（`search_sql`）：内存索引尚未就绪或命中为空时，直接 ILIKE 基础表。

打分只用于排序，不参与过滤判定（过滤是「每个词都必须命中」的 AND 语义）。
"""
import difflib
import logging
import re
import time
from typing import Optional, Sequence

from .. import config as cfg
from .. import db
from ..utils import as_int, norm_page, page_result

log = logging.getLogger("ghradar.search")

_INDEX: dict = {"at": 0.0, "rows": [], "ready": False, "meta": {}}
_INDEX_TTL = 3700.0

# 近义词表（双向展开；可用 gh_app_setting 的 search.synonyms 覆盖/追加）
_SYNONYMS_RAW = {
    "视频": ["video", "ffmpeg", "播放器", "player"],
    "图像": ["image", "picture", "图片", "视觉"],
    "图片": ["image", "photo", "图像"],
    "图表": ["chart", "可视化", "visualization", "plot", "echarts"],
    "可视化": ["visualization", "chart", "dashboard", "看板"],
    "数据库": ["database", "db", "sql", "mysql", "postgres", "存储"],
    "爬虫": ["crawler", "spider", "scrape", "抓取", "crawl"],
    "大模型": ["llm", "gpt", "模型", "ai", "language model"],
    "模型": ["model", "llm", "ai"],
    "人工智能": ["ai", "ml", "machine learning", "深度学习"],
    "深度学习": ["deep learning", "pytorch", "tensorflow", "神经网络"],
    "前端": ["frontend", "react", "vue", "web ui"],
    "后端": ["backend", "server", "api", "服务端"],
    "终端": ["terminal", "cli", "命令行", "shell", "console"],
    "命令行": ["cli", "terminal", "shell"],
    "编辑器": ["editor", "ide", "vim", "vscode"],
    "容器": ["docker", "container", "k8s", "kubernetes"],
    "代理": ["proxy", "vpn", "clash", "翻墙"],
    "加密": ["encrypt", "crypto", "encryption", "aes", "密码"],
    "人脸": ["face", "facial", "人脸识别"],
    "语音": ["audio", "speech", "tts", "asr", "声音"],
    "音乐": ["music", "音频", "播放"],
    "笔记": ["note", "notes", "markdown", "知识库"],
    "博客": ["blog", "静态站点", "static site"],
    "监控": ["monitor", "metrics", "prometheus", "观测"],
    "网关": ["gateway", "api gateway", "反向代理"],
    "缓存": ["cache", "redis", "memcached"],
    "搜索": ["search", "检索", "elasticsearch", "全文搜索"],
    "下载": ["download", "下载器", "downloader"],
    "网盘": ["cloud drive", "clouddrive", "文件管理", "file manager"],
    "自动化": ["automation", "workflow", "脚本", "script"],
    "工作流": ["workflow", "自动化", "pipeline"],
    "测试": ["test", "testing", "pytest", "单元测试"],
    "安全": ["security", "漏洞", "vulnerability", "扫描"],
    "游戏": ["game", "engine", "游戏引擎"],
    "量化": ["quant", "trading", "交易", "回测"],
    "文档": ["docs", "documentation", "文档站", "wiki"],
    "代码生成": ["codegen", "code generation", "代码补全"],
    "智能体": ["agent", "agents", "autonomous"],
    "知识库": ["knowledge base", "rag", "向量库", "vector database"],
    "推理": ["inference", "serving", "部署推理"],
}

_SYNONYMS_CUSTOM: dict = {"at": 0.0, "map": {}}
_SYNONYMS_TTL = 600.0
_SYN_BY_TOKEN: dict[str, set[str]] = {}


def _norm(text) -> str:
    """归一化：小写 + 全角转半角 + 压缩空白。"""
    s = str(text or "")
    out = []
    for ch in s:
        code = ord(ch)
        if code == 0x3000:
            out.append(" ")
        elif 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        else:
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip().lower()


def _synonym_map() -> dict[str, set[str]]:
    """近义词表（内置 + 数据库配置），首字母索引到 token。"""
    now = time.time()
    if _SYN_BY_TOKEN and (now - _SYNONYMS_CUSTOM["at"]) < _SYNONYMS_TTL:
        return _SYN_BY_TOKEN
    merged: dict[str, set[str]] = {}
    for k, vals in _SYNONYMS_RAW.items():
        group = {_norm(k)} | {_norm(v) for v in vals}
        merged.setdefault(_norm(k), set()).update(group)
    # 数据库自定义（gh_app_setting['search.synonyms'] = {"词": ["近义", ...]}），覆盖/追加
    try:
        row = db.query_one("SELECT value FROM gh_app_setting WHERE key = %s",
                           ["search.synonyms"])
        custom = row.get("value") if row else None
        if isinstance(custom, dict) and "v" in custom:
            custom = custom["v"]
        if isinstance(custom, dict):
            _SYNONYMS_CUSTOM["map"] = custom
    except Exception:  # noqa: BLE001
        pass
    try:
        custom = _SYNONYMS_CUSTOM["map"]
        for k, vals in (custom or {}).items():
            group = {_norm(k)} | {_norm(v) for v in (vals or [])}
            merged.setdefault(_norm(k), set()).update(group)
    except Exception:  # noqa: BLE001
        pass
    _SYNONYMS_CUSTOM["at"] = now
    _SYN_BY_TOKEN.clear()
    _SYN_BY_TOKEN.update(merged)
    return _SYN_BY_TOKEN


def _expand(word: str) -> set[str]:
    """一个词 → 同义变体集合（含自身；中文长词补二元组兜底）。"""
    w = _norm(word)
    out = {w} if w else set()
    syn = _synonym_map()
    for key, group in syn.items():
        if key and (key == w or key in w):
            out.update(group)
    if len(w) >= 3 and re.search(r"[\u4e00-\u9fff]", w):
        out.update(w[i:i + 2] for i in range(len(w) - 1))
    return {x for x in out if x}


def tokenize(q: str) -> list[set[str]]:
    """查询串 → 若干「同义词组」；组间 AND，组内 OR。"""
    q = _norm(q)
    if not q:
        return []
    parts = [p for p in re.split(r"[\s,;/|+、，；／·]+", q) if p]
    groups = []
    for p in parts:
        g = _expand(p)
        if g:
            groups.append(g)
    return groups


# ---------------------------------------------------------------- 内存索引
_INDEX_SQL = (
    "SELECT id, full_name, owner, name, description, summary, ai_summary, lang, "
    "       license_spdx, stars, star_gain_1d, star_gain_7d, star_gain_30d, "
    "       latest_version, repo_updated_at, repo_pushed_at, is_major, html_url, "
    "       honor_weeks, topics "
    "FROM gh_repo WHERE stars >= %s ORDER BY stars DESC"
)


def _topics_text(t) -> str:
    if not t:
        return ""
    try:
        if isinstance(t, (list, tuple)):
            return " ".join(str(x) for x in t)
        return str(t)
    except Exception:  # noqa: BLE001
        return ""


def build_index(force: bool = False) -> dict:
    """把基础信息仓库读进内存（随预热重建）。返回索引元信息。"""
    now = time.time()
    if not force and _INDEX["ready"] and (now - _INDEX["at"]) < _INDEX_TTL:
        return _INDEX["meta"]
    started = time.time()
    ms = as_int(cfg.SEARCH_INDEX_MIN_STARS, 50)
    rows = db.query_all(_INDEX_SQL, [max(0, ms)])
    packed = []
    for r in rows:
        name = _norm(r.get("name"))
        full = _norm(r.get("full_name"))
        desc = _norm(r.get("description"))
        summ = _norm(r.get("summary"))
        ai = _norm(r.get("ai_summary"))
        topics = _norm(_topics_text(r.get("topics")))
        blob = " ".join(x for x in (full, name, desc, summ, ai, topics) if x)
        packed.append({
            "id": r.get("id"), "full_name": r.get("full_name"), "owner": r.get("owner"),
            "name": r.get("name"), "description": r.get("description"),
            "summary": r.get("summary"), "ai_summary": r.get("ai_summary"),
            "lang": r.get("lang"), "license_spdx": r.get("license_spdx"),
            "stars": as_int(r.get("stars")), "star_gain_1d": as_int(r.get("star_gain_1d")),
            "star_gain_7d": as_int(r.get("star_gain_7d")),
            "star_gain_30d": as_int(r.get("star_gain_30d")),
            "latest_version": r.get("latest_version"),
            "repo_updated_at": r.get("repo_updated_at"),
            "repo_pushed_at": r.get("repo_pushed_at"),
            "is_major": bool(r.get("is_major")), "html_url": r.get("html_url"),
            "honor_weeks": r.get("honor_weeks") or "",
            "_blob": blob, "_name": name, "_full": full,
            "_ai": ai, "_sum": summ, "_desc": desc,
        })
    _INDEX.update({
        "at": time.time(), "rows": packed, "ready": True,
        "meta": {"repos": len(packed), "min_stars": ms,
                 "built_in_ms": int((time.time() - started) * 1000),
                 "built_at": time.strftime("%Y-%m-%d %H:%M:%S")},
    })
    log.info("搜索索引已重建: %s 个仓, 门槛 stars>=%s, 耗时 %sms",
             len(packed), ms, _INDEX["meta"]["built_in_ms"])
    return _INDEX["meta"]


def index_status() -> dict:
    m = dict(_INDEX["meta"])
    m["ready"] = bool(_INDEX["ready"])
    m["age_s"] = int(time.time() - _INDEX["at"]) if _INDEX["at"] else None
    m["ttl_s"] = int(_INDEX_TTL)
    return m


# ---------------------------------------------------------------- 打分
def _fuzzy_score(tok: str, name: str) -> int:
    """项目名模糊匹配（编辑相似度）。带廉价的长度/首字预筛，避免全表 SequenceMatcher。"""
    if not name or not tok or len(tok) < 4:
        return 0
    if abs(len(tok) - len(name)) > 3:
        return 0
    if name[:1] != tok[:1]:
        return 0
    ratio = difflib.SequenceMatcher(None, tok, name).ratio()
    if ratio < cfg.SEARCH_FUZZY_RATIO:
        return 0
    return int(20 + 20 * ratio)


def _score_row(row: dict, groups: Sequence[set], allow_fuzzy: bool = False) -> int:
    """每个同义词组都必须命中（AND），命中越精准得分越高。"""
    score = 0
    for g in groups:
        best = 0
        for tok in g:
            if tok == row["_name"]:
                best = max(best, 120)
            elif tok == row["_full"]:
                best = max(best, 110)
            elif row["_name"].startswith(tok):
                best = max(best, 96)
            elif row["_full"].startswith(tok):
                best = max(best, 88)
            elif tok in row["_name"]:
                best = max(best, 78)
            elif tok in row["_full"]:
                best = max(best, 70)
            elif tok in row["_ai"]:
                best = max(best, 54)
            elif tok in row["_sum"]:
                best = max(best, 46)
            elif tok in row["_desc"]:
                best = max(best, 40)
        if not best and allow_fuzzy:
            for tok in g:
                best = max(best, _fuzzy_score(tok, row["_name"]))
        if not best:
            return 0
        score += best
    return score


def _pass_filters(row: dict, min_stars: int, langs: set, license_spdx: Optional[str],
                  exclude_major: bool) -> bool:
    if row["stars"] < min_stars:
        return False
    if langs and (row["lang"] or "") not in langs:
        return False
    if license_spdx and (row["license_spdx"] or "") != license_spdx:
        return False
    if exclude_major and row["is_major"]:
        return False
    return True


def _sort_rows(hits: list[tuple[int, dict]], sort: Optional[str], order: str) -> None:
    """默认按匹配得分 → star 量倒序；显式排序列头时按该列（倒序/正序）。"""
    desc = (order or "desc").lower() != "asc"
    key = (sort or "").lower()
    if key == "stars":
        hits.sort(key=lambda x: x[1]["stars"], reverse=desc)
    elif key in ("gain", "gain_7d"):
        hits.sort(key=lambda x: x[1]["star_gain_7d"] or 0, reverse=desc)
    elif key == "gain_30d":
        hits.sort(key=lambda x: x[1]["star_gain_30d"] or 0, reverse=desc)
    elif key == "name":
        hits.sort(key=lambda x: x[1]["_full"], reverse=desc)
    elif key == "updated":
        hits.sort(key=lambda x: str(x[1].get("repo_updated_at") or ""), reverse=desc)
    else:
        hits.sort(key=lambda x: (x[0], x[1]["stars"]), reverse=True)


# ---------------------------------------------------------------- 对外查询
def _clean(row: dict) -> dict:
    """去掉内部检索字段（_blob 等），只回前端要的列。"""
    out = {k: v for k, v in row.items() if not k.startswith("_")}
    out["gain"] = 0
    out["source"] = "repo_index"
    return out


def search_sql(q: str, min_stars: int, langs: Optional[Sequence[str]] = None,
               license_spdx: Optional[str] = None) -> list[dict]:
    """SQL 兜底：直接 ILIKE 基础信息仓库（索引未就绪 / 内存未命中时用）。"""
    terms = [t for t in re.split(r"[\s,;/|+、，；／]+", _norm(q)) if t][:6]
    if not terms:
        return []
    where = ["stars >= %s"]
    params: list = [min_stars]
    if langs:
        where.append("lang = ANY(%s)")
        params.append(list(langs))
    if license_spdx:
        where.append("license_spdx = %s")
        params.append(license_spdx)
    for t in terms:
        where.append("(full_name ILIKE %s OR name ILIKE %s OR COALESCE(description,'') ILIKE %s "
                     "OR COALESCE(summary,'') ILIKE %s OR COALESCE(ai_summary,'') ILIKE %s)")
        params.extend([f"%{t}%"] * 5)
    return db.query_all(
        "SELECT id, full_name, owner, name, description, summary, ai_summary, lang, "
        "license_spdx, stars, star_gain_7d, star_gain_30d, latest_version, "
        "repo_updated_at, repo_pushed_at, is_major, html_url, honor_weeks "
        "FROM gh_repo WHERE " + " AND ".join(where) +
        " ORDER BY stars DESC LIMIT %s", params + [200])


def search(q: str, langs=None, license_spdx=None, min_stars=None, exclude_major=None,
           sort=None, order="desc", page=1, page_size=100, top_n=None) -> dict:
    """关键字搜索（走基础信息仓库，不按排行榜取数）。"""
    started = time.time()
    groups = tokenize(q)
    if not groups:
        return page_result([], 0, page, page_size)
    ms = as_int(cfg.DEFAULT_MIN_STARS, 50) if min_stars is None else as_int(min_stars)
    langset = {x for x in (langs or []) if x}

    meta: dict = {}
    index_ok = False
    sql_fallback = False
    if cfg.SEARCH_INDEX_ENABLED:
        try:
            meta = build_index()
            index_ok = bool(_INDEX["ready"])
        except Exception:  # noqa: BLE001
            log.warning("搜索索引构建失败，改用 SQL 兜底", exc_info=True)

    hits: list[tuple[int, dict]] = []
    if index_ok:
        for row in _INDEX["rows"]:
            if not _pass_filters(row, ms, langset, license_spdx, bool(exclude_major)):
                continue
            s = _score_row(row, groups)
            if s:
                hits.append((s, row))
        if not hits:      # 严格匹配没结果 → 允许项目名模糊匹配（编辑相似度）
            for row in _INDEX["rows"]:
                if not _pass_filters(row, ms, langset, license_spdx, bool(exclude_major)):
                    continue
                s = _score_row(row, groups, allow_fuzzy=True)
                if s:
                    hits.append((s, row))
        if not hits:
            # ★内存索引仍有门槛（默认 stars>=50）→ 未命中时 SQL 兜底查**整个**基础仓库，
            #   这样「查询整个的基础信息的仓库」对小仓（stars<50）也成立。
            try:
                raw = search_sql(q, 0, sorted(langset) or None, license_spdx)
            except Exception:  # noqa: BLE001
                log.warning("搜索 SQL 兜底失败", exc_info=True)
                raw = []
            if exclude_major:
                raw = [r for r in raw if not r.get("is_major")]
            if raw:
                hits = [(0, {**r, "_full": _norm(r.get("full_name")),
                             "_name": _norm(r.get("name")), "_blob": "",
                             "_ai": "", "_sum": "", "_desc": ""}) for r in raw]
                sql_fallback = True
        rows = [row for _, row in hits]
        _sort_rows(hits, sort, order)
        rows = [row for _, row in hits]
    else:
        rows = search_sql(q, ms, sorted(langset) or None, license_spdx)
        if exclude_major:
            rows = [r for r in rows if not r.get("is_major")]
        hits = [(0, {**r, "_blob": "", "_name": _norm(r.get("name")),
                     "_full": _norm(r.get("full_name")), "_ai": "", "_sum": "",
                     "_desc": ""}) for r in rows]
        _sort_rows(hits, sort, order)
        rows = [{k: v for k, v in r.items() if not k.startswith("_")} for _, r in hits]

    total = len(rows)
    if top_n:
        p, size = 1, as_int(top_n, 20)
    else:
        p, size = norm_page(page, page_size, 100)
    chunk = rows[(p - 1) * size:p * size]
    items = [_clean(r) for r in chunk]
    try:
        from . import honor_service
        honor_service.attach(items)
    except Exception:  # noqa: BLE001
        log.warning("搜索荣誉注入失败", exc_info=True)

    res = page_result(items, total, p, size)
    res.update({
        "metric": "search", "metric_label": "关键字搜索（基础信息仓库）",
        "source": ("repo_index+sql" if sql_fallback
                   else ("repo_index" if index_ok else "sql")),
        "period_type": "search", "period_key": None,
        "query_tokens": sorted({t for g in groups for t in list(g)[:3]})[:12],
        "index": meta or index_status(),
        "elapsed_ms": int((time.time() - started) * 1000),
    })
    return res



