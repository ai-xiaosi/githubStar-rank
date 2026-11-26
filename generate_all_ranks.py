#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成所有排名文档"""
import subprocess
import json
import os

base_dir = '/home/zhuyq/nas_4t/codex_project/githubstar-rank/rank-docs'

def get_weekly_ranks(weeks_count=8):
    """获取周排名数据"""
    print("=== 获取周排名数据 ===")
    weeks = []
    for i in range(weeks_count):
        period_key = f"2026-W{47-i}"
        result = subprocess.run(
            ['curl', '-s', f'http://localhost:9951/api/ranks?metric=stars&period_type=week&period_key={period_key}&sort=stars&order=desc&min_stars=50&exclude_major=false&page=1&limit=100'],
            capture_output=True, text=True
        )
        data = json.loads(result.stdout)
        items = data.get('data', {}).get('items', []) if data.get('data') else []
        weeks.append({'period_key': period_key, 'items': items[:100]})
        print(f"  {period_key}: {len(items)} 条数据")
    return weeks

def get_daily_ranks(days_count=7):
    """获取日排名数据"""
    print("\n=== 获取日排名数据 ===")
    days = []
    for i in range(days_count):
        period_key = f"2026-11-{14-i:02d}"  # 假设数据从11月14日开始
        result = subprocess.run(
            ['curl', '-s', f'http://localhost:9951/api/ranks?metric=stars&period_type=day&period_key={period_key}&sort=stars&order=desc&min_stars=50&exclude_major=false&page=1&limit=100'],
            capture_output=True, text=True
        )
        data = json.loads(result.stdout)
        items = data.get('data', {}).get('items', []) if data.get('data') else []
        days.append({'period_key': period_key, 'items': items[:100]})
        print(f"  {period_key}: {len(items)} 条数据")
    return days

def get_monthly_ranks(months_count=3):
    """获取月排名数据"""
    print("\n=== 获取月排名数据 ===")
    months = []
    for i in range(months_count):
        # 假设数据从2026-09开始
        year = 2026
        month = 9 - i
        if month < 1:
            month = 12
            year -= 1
        period_key = f"{year}-{month:02d}"
        result = subprocess.run(
            ['curl', '-s', f'http://localhost:9951/api/ranks?metric=stars&period_type=month&period_key={period_key}&sort=stars&order=desc&min_stars=50&exclude_major=false&page=1&limit=100'],
            capture_output=True, text=True
        )
        data = json.loads(result.stdout)
        items = data.get('data', {}).get('items', []) if data.get('data') else []
        months.append({'period_key': period_key, 'items': items[:100]})
        print(f"  {period_key}: {len(items)} 条数据")
    return months

def generate_weekly_docs(weeks):
    """生成周排文档"""
    print("\n=== 生成周排文档 ===")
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

def generate_daily_docs(days):
    """生成日排文档"""
    print("\n=== 生成日排文档 ===")
    for day in days:
        filename = f"{day['period_key']}.md"
        filepath = os.path.join(base_dir, 'day', filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# {day['period_key']} 日榜 Top100\n\n")
            f.write(f"> 排名周期: {day['period_key']}\n\n")
            f.write("| 排名 | 仓库名称 | Star 数 | 新增 Star |\n")
            f.write("|---|---|---|---|\n")
            for i, item in enumerate(day['items'][:100], 1):
                full_name = item.get('full_name', '')
                stars = item.get('stars', 0)
                gain = item.get('gain', 0)
                f.write(f"| {i} | {full_name} | {stars} | {gain} |\n")
        print(f"  生成: {filepath}")

def generate_monthly_docs(months):
    """生成月排文档"""
    print("\n=== 生成月排文档 ===")
    for month in months:
        filename = f"{month['period_key']}.md"
        filepath = os.path.join(base_dir, 'month', filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# {month['period_key']} 月榜 Top100\n\n")
            f.write(f"> 排名周期: {month['period_key']}\n\n")
            f.write("| 排名 | 仓库名称 | Star 数 | 新增 Star |\n")
            f.write("|---|---|---|---|\n")
            for i, item in enumerate(month['items'][:100], 1):
                full_name = item.get('full_name', '')
                stars = item.get('stars', 0)
                gain = item.get('gain', 0)
                f.write(f"| {i} | {full_name} | {stars} | {gain} |\n")
        print(f"  生成: {filepath}")

def update_index_files(weeks, days, months):
    """更新索引文件"""
    print("\n=== 更新索引文件 ===")
    # 周排名索引
    week_index_path = os.path.join(base_dir, 'README.md')
    with open(week_index_path, 'w', encoding='utf-8') as f:
        f.write("# GitHub 飙升雷达 · 排名文档\n\n")
        f.write("## 周排名\n\n")
        for week in weeks:
            f.write(f"- [{week['period_key']}]({week['period_key']}.md)\n")
        f.write("\n")
    print(f"  生成: {week_index_path}")

    # 日榜索引
    day_index_path = os.path.join(base_dir, 'day', 'README.md')
    with open(day_index_path, 'w', encoding='utf-8') as f:
        f.write("# 日榜索引\n\n")
        for day in days:
            f.write(f"- [{day['period_key']}]({day['period_key']}.md)\n")
    print(f"  生成: {day_index_path}")

    # 月榜索引
    month_index_path = os.path.join(base_dir, 'month', 'README.md')
    with open(month_index_path, 'w', encoding='utf-8') as f:
        f.write("# 月榜索引\n\n")
        for month in months:
            f.write(f"- [{month['period_key']}]({month['period_key']}.md)\n")
    print(f"  生成: {month_index_path}")

# 执行
weeks = get_weekly_ranks(8)
days = get_daily_ranks(7)
months = get_monthly_ranks(3)

generate_weekly_docs(weeks)
generate_daily_docs(days)
generate_monthly_docs(months)
update_index_files(weeks, days, months)

print("\n=== 完成 ===")
