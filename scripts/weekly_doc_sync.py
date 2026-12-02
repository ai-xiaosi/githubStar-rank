#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每周榜单文档同步（固定脚本，不做任何模型调用、不交互）。

做四件事，全部幂等：
  1. 取「本周 / 上周」两个 ISO 周的 gain 周榜 Top100，重写 rank-docs/week/<key>.md
  2. 重建 rank-docs/README.md 的周 / 日 / 月索引（扫描目录，最新在前）
  3. 重写根 README.md 的「三、上周飙升 TOP 50」与「八、排名文档索引 → 周榜」两段
  4. git add rank-docs README.md，有变更才 commit + push origin HEAD

由 scripts/biweekly_doc_sync.sh 调用，后者由 systemd user timer
ghradar-doc-sync.timer 每周触发一次。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta

API = "http://localhost:9951"
ROOT = "/home/zhuyq/nas_4t/codex_project/githubstar-rank"
WEEK_DIR = os.path.join(ROOT, "rank-docs", "week")
DAY_DIR = os.path.join(ROOT, "rank-docs", "day")
MONTH_DIR = os.path.join(ROOT, "rank-docs", "month")
DOCS_README = os.path.join(ROOT, "rank-docs", "README.md")
ROOT_README = os.path.join(ROOT, "README.md")
TOP_N = 100
TOP50_N = 50


def log(msg: str) -> None:
    print(msg, flush=True)


def iso_week_key(d: date) -> str:
    y, w, _ = d.isocalendar()
    return "%d-W%02d" % (y, w)


def week_bounds(week_key: str):
    """'2026-W48' -> (周期首日, 周期末日)"""
    y, w = week_key.split("-W")
    start = date.fromisocalendar(int(y), int(w), 1)
    return start, start + timedelta(days=6)


def fetch_rank(week_key: str, metric: str = "gain", limit: int = TOP_N, retries: int = 4):
    url = ("%s/api/ranks?metric=%s&period_type=week&period_key=%s"
           "&sort=%s&order=desc&min_stars=50&exclude_major=false&page=1&limit=%d"
           % (API, metric, week_key, metric, limit))
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8", "replace")
            data = json.loads(raw, strict=False)
            body = data.get("data") or {}
            return body.get("items") or []
        except Exception as e:  # noqa: BLE001
            last_err = e
            wait = 5 * (attempt + 1)
            log("  %s 第 %d 次取数失败: %s，%ds 后重试" % (week_key, attempt + 1, e, wait))
            time.sleep(wait)
    raise last_err if last_err else RuntimeError("取数失败")


def fmt_int(v) -> str:
    try:
        return "{:,}".format(int(v or 0))
    except (TypeError, ValueError):
        return "0"


def lang_of(it: dict) -> str:
    return it.get("lang") or "—"


def lic_of(it: dict) -> str:
    return it.get("license_spdx") or it.get("license_name") or "—"


def write_week_doc(week_key: str, items) -> str:
    os.makedirs(WEEK_DIR, exist_ok=True)
    path = os.path.join(WEEK_DIR, "%s.md" % week_key)
    if not items:
        if os.path.exists(path):
            log("  %s 无数据，保留已有文档不覆盖" % week_key)
        else:
            log("  %s 无数据且无旧文档，本次不生成" % week_key)
        return path
    start, end = week_bounds(week_key)
    lines = [
        "# %s 周榜 Top100" % week_key,
        "",
        "> 周期：%s ｜ 口径：GitHub 官方 stargazers 历史计算的 star **净增**排名（前 100）" % week_key,
        "> 数据窗口：%s ~ %s ｜ 生成时间：%s" % (start.isoformat(), end.isoformat(),
                                                datetime.now().strftime("%Y-%m-%d %H:%M")),
        "",
        "| 排名 | 仓库名称 | 语言 | 协议 | 本期新增 |",
        "|---|---|---|---|---|",
    ]
    for i, it in enumerate(items[:TOP_N], 1):
        full_name = it.get("full_name") or ""
        url = it.get("html_url") or ("https://github.com/" + full_name)
        lines.append("| %d | [%s](%s) | %s | %s | +%s |"
                     % (i, full_name, url, lang_of(it), lic_of(it), fmt_int(it.get("gain"))))
    if not items:
        lines.append("")
        lines.append("> 该周暂无排名数据（快照未计算或数据源未覆盖）。")
    lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    log("  写入 %s（%d 行）" % (os.path.relpath(path, ROOT), len(items)))
    return path


def week_keys_on_disk():
    if not os.path.isdir(WEEK_DIR):
        return []
    out = []
    for name in os.listdir(WEEK_DIR):
        if name.endswith(".md") and "-W" in name and name != "README.md":
            out.append(name[:-3])
    out.sort(reverse=True)
    return out


def day_keys_on_disk():
    if not os.path.isdir(DAY_DIR):
        return []
    return sorted([n[:-3] for n in os.listdir(DAY_DIR)
                   if n.endswith(".md") and n != "README.md"], reverse=True)


def month_keys_on_disk():
    if not os.path.isdir(MONTH_DIR):
        return []
    return sorted([n[:-3] for n in os.listdir(MONTH_DIR)
                   if n.endswith(".md") and n != "README.md"], reverse=True)


def build_docs_readme():
    lines = [
        "# GitHub 飙升雷达 · 排名文档索引",
        "",
        "> 归档目录：每期一份 Top100 明细（排名 / 仓库 / 语言 / 协议 / 本期新增）。"
        "全部期次的入口同时汇总在项目根 [`README.md`](../README.md#八排名文档索引)。",
        "",
        "> 自动同步：`scripts/biweekly_doc_sync.sh` + systemd user timer `ghradar-doc-sync.timer`，"
        "每周重生成一次并提交到 GitHub。",
        "",
        "## 周榜（最新在前）",
        "",
    ]
    for k in week_keys_on_disk():
        lines.append("- [%s](week/%s.md)" % (k, k))
    lines += ["", "## 日榜（最新在前）", ""]
    for k in day_keys_on_disk():
        lines.append("- [%s](day/%s.md)" % (k, k))
    lines += ["", "## 月榜（最新在前）", ""]
    for k in month_keys_on_disk():
        lines.append("- [%s](month/%s.md)" % (k, k))
    lines.append("")
    with open(DOCS_README, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    log("  重建 rank-docs/README.md")


def replace_block(text: str, start_marker: str, end_marker: str, new_block: str) -> str:
    i = text.find(start_marker)
    if i < 0:
        raise SystemExit("根 README 找不到区块起点: %r" % start_marker)
    j = text.find(end_marker, i + len(start_marker))
    if j < 0:
        raise SystemExit("根 README 找不到区块终点: %r" % end_marker)
    return text[:i] + new_block + text[j:]


def build_top50_block(week_key: str, items) -> str:
    start, end = week_bounds(week_key)
    out = [
        "## 三、上周飙升 TOP 50（%s）" % week_key,
        "",
        "> 口径：**周榜 star 净增排名**，取本库 `gh_rank_snapshot` 的 `week / %s`"
        "（%s ~ %s）gain 榜前 50 名。增量来自 GitHub 官方 stargazers 历史，不是本地两次快照相减。"
        "本段由 `scripts/weekly_doc_sync.sh` 每周自动重写。"
        % (week_key, start.isoformat(), end.isoformat()),
        "",
        "| # | 项目 | 语言 | 协议 | 本周新增 |",
        "|---|---|---|---|---|",
    ]
    for i, it in enumerate(items[:TOP50_N], 1):
        full_name = it.get("full_name") or ""
        url = it.get("html_url") or ("https://github.com/" + full_name)
        out.append("| %d | [`%s`](%s) | %s | %s | +%s |"
                   % (i, full_name, url, lang_of(it), lic_of(it), fmt_int(it.get("gain"))))
    out += [
        "",
        "> 榜单每天都在动，这里只是上周的切片。想看实时数据，直接上 "
        '<a href="https://git.ldquanyi.cn/" target="_blank" rel="noopener"><b>git.ldquanyi.cn</b></a>；'
        "历史各期明细见文末 [排名文档索引](#八排名文档索引)。",
        "",
    ]
    return "\n".join(out)


def build_index_week_block() -> str:
    out = ["### 周榜（每周一更新，最新在前）", ""]
    for k in week_keys_on_disk():
        out.append("- [%s](rank-docs/week/%s.md)" % (k, k))
    out.append("")
    return "\n".join(out)


def sync_root_readme(prev_week_key: str, prev_items):
    with open(ROOT_README, encoding="utf-8") as f:
        text = f.read()
    text = replace_block(text, "## 三、上周飙升 TOP 50",
                         "## 四、", build_top50_block(prev_week_key, prev_items))
    text = replace_block(text, "### 周榜（每周一更新，最新在前）",
                         "### 日榜", build_index_week_block())
    with open(ROOT_README, "w", encoding="utf-8") as f:
        f.write(text)
    log("  重写根 README.md（TOP50 + 周榜索引）")


def git_sync(week_label: str) -> int:
    def run(args, check=True):
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        if p.returncode != 0 and check:
            log("  git 失败: %s\n%s%s" % (" ".join(args), p.stdout, p.stderr))
        return p

    run(["git", "add", "-A", "rank-docs", "README.md"])
    diff = run(["git", "diff", "--cached", "--quiet"], check=False)
    if diff.returncode == 0:
        log("  文档无变化，跳过提交")
        return 0
    msg = "docs(rank-docs): 每周自动同步 %s" % week_label
    p = run(["git", "-c", "user.name=ghradar-doc-sync",
             "-c", "user.email=ghradar-doc-sync@local",
             "commit", "-m", msg])
    if p.returncode != 0:
        return 1
    log("  已提交: %s" % msg)
    p = run(["git", "push", "origin", "HEAD"])
    if p.returncode != 0:
        return 1
    log("  已推送到 origin")
    return 0


def main() -> int:
    today = date.today()
    cur_key = iso_week_key(today)
    prev_key = iso_week_key(today - timedelta(days=7))
    log("== 每周文档同步 %s（本周 %s / 上周 %s）" % (datetime.now().isoformat(timespec="seconds"),
                                                cur_key, prev_key))
    stats = {}
    failed = []
    for key in (prev_key, cur_key):
        try:
            items = fetch_rank(key, "gain", TOP_N)
        except Exception as e:  # noqa: BLE001
            log("  %s 取数失败（保留已有文档，不写空文件）: %s" % (key, e))
            failed.append(key)
            continue
        write_week_doc(key, items)
        stats[key] = items

    build_docs_readme()
    if stats.get(prev_key):
        sync_root_readme(prev_key, stats[prev_key])
    else:
        log("  上周取数失败，根 README 的 TOP50 段保持原样")
    rc = git_sync("%s,%s" % (prev_key, cur_key))
    return rc if not failed else max(rc, 2)


if __name__ == "__main__":
    sys.exit(main())
