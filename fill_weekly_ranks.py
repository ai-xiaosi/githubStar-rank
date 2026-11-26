#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补齐6月以后的周榜数据"""
import subprocess
import json
import os

base_dir = 'rank-docs'

def get_weekly_ranks_from_june():
    """获取从6月开始的周排名数据"""
    print("=== 获取从6月开始的周排名数据 ===")
    weeks = []
    # 从2026-W24（6月）到2026-W47（11月）
    for w in range(24, 48):
        period_key = f"2026-W{w}"
        result = subprocess.run(
            ['curl', '-s', f'http://localhost:9951/api/ranks?metric=stars&period_type=week&period_key={period_key}&sort=stars&order=desc&min_stars=50&exclude_major=false&page=1&limit=100'],
            capture_output=True, text=True
        )
        data = json.loads(result.stdout)
        items = data.get('data', {}).get('items', []) if data.get('data') else []
        weeks.append({'period_key': period_key, 'items': items[:100]})
        print(f"  {period_key}: {len(items)} 条数据")
    return weeks

def generate_weekly_docs(weeks):
    """生成周排文档"""
    print("\n=== 生成周排文档 ===")
    for week in weeks:
        if len(week['items']) > 0:  # 只生成有数据的周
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

# 执行
weeks = get_weekly_ranks_from_june()
generate_weekly_docs(weeks)

print("\n=== 完成 ===")
