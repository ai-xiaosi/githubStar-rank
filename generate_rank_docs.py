#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成排名文档"""
import subprocess
import json
import os

base_dir = '/home/zhuyq/nas_4t/codex_project/githubstar-rank/rank-docs'

# 1. 获取最近8周的排名数据
print("=== 获取最近8周排名数据 ===")
weeks = []
for i in range(8):
    period_key = f"2026-W{47-i}"
    result = subprocess.run(
        ['curl', '-s', f'http://localhost:9951/api/ranks?metric=stars&period_type=week&period_key={period_key}&sort=stars&order=desc&min_stars=50&exclude_major=false&page=1&limit=100'],
        capture_output=True, text=True
    )
    data = json.loads(result.stdout)
    # 修正：API返回结构是 data['data']['items']
    items = data.get('data', {}).get('items', []) if data.get('data') else []
    weeks.append({'period_key': period_key, 'items': items[:100]})
    print(f"  {period_key}: {len(items)} 条数据")

# 2. 生成周排Markdown文件
print("\n=== 生成周排Markdown文件 ===")
for week in weeks:
    filename = f"{week['period_key']}.md"
    filepath = os.path.join(base_dir, 'week', filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(f"# {week['period_key']} 周排名 Top100\n\n")
        f.write(f"> 排名周期: {week['period_key']}\n\n")
        f.write("| 排名 | 仓库名称 | Star 数 | 新增 Star |\n")
        f.write("|---|---|---|---|\n")
        for i, item in enumerate(week['items'][:100], 1):
            full_name = item.get('full_name', '')
            stars = item.get('stars', 0)
            gain = item.get('gain', 0)
            f.write(f"| {i} | {full_name} | {stars} | {gain} |\n")
    print(f"  生成: {filepath}")

# 3. 生成索引文件
print("\n=== 生成索引文件 ===")
# 周排名索引
week_index_path = os.path.join(base_dir, 'README.md')
with open(week_index_path, 'w', encoding='utf-8') as f:
    f.write("# GitHub 飙升雷达 · 排名文档\n\n")
    f.write("## 周排名\n\n")
    for week in weeks:
        f.write(f"- [{week['period_key']}]({week['period_key']}.md)\n")
    f.write("\n")
print(f"  生成: {week_index_path}")

# 日榜和月榜索引
day_index_path = os.path.join(base_dir, 'day', 'README.md')
with open(day_index_path, 'w', encoding='utf-8') as f:
    f.write("# 日榜索引\n\n")
    f.write("（待生成）\n")
print(f"  生成: {day_index_path}")

month_index_path = os.path.join(base_dir, 'month', 'README.md')
with open(month_index_path, 'w', encoding='utf-8') as f:
    f.write("# 月榜索引\n\n")
    f.write("（待生成）\n")
print(f"  生成: {month_index_path}")

print("\n=== 完成 ===")
