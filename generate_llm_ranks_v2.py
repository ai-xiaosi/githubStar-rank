#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""使用vLLM模型生成日榜和月榜"""
import subprocess
import json
import os
import time

# 从.env.dev获取LLM配置
with open('.env.dev', 'r') as f:
    env_content = f.read()
    
llm_base_url = "https://ai.xiaosi.vip/v1"
llm_model = "vllm-qwen3.6-35b-a3b-un"

# 提取API密钥
llm_api_key = ""
for line in env_content.split('\n'):
    if line.startswith('GH_LLM_API_KEY='):
        llm_api_key = line.split('=', 1)[1].strip()
        break

if not llm_api_key:
    print("未找到LLM API密钥")
    exit(1)

def call_llm_with_file(prompt_file):
    """使用文件调用vLLM模型"""
    url = f"{llm_base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {llm_api_key}",
        "Content-Type": "application/json"
    }
    
    # 读取提示文件
    with open(prompt_file, 'r') as f:
        prompt = f.read()
    
    payload = {
        "model": llm_model,
        "messages": [
            {"role": "system", "content": "你是一个专业的数据分析师，负责生成清晰的排名文档。请移除敏感字，保留核心排名信息。"},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "max_tokens": 4000
    }
    
    import tempfile
    import time
    max_retries = 3
    for attempt in range(max_retries):
        try:
            # 将 JSON 数据写入临时文件，避免参数过长
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as tmp:
                tmp.write(json.dumps(payload))
                tmp_path = tmp.name
            result = subprocess.run(
                ['curl', '-s', '-X', 'POST', url, '-H', 'Authorization: Bearer ' + llm_api_key, '-H', 'Content-Type: application/json', '-d', '@' + tmp_path],
                capture_output=True, text=True, timeout=300
            )
            os.unlink(tmp_path)
            if result.returncode != 0:
                print(f"curl错误 (尝试 {attempt+1}/{max_retries}): {result.stderr[:100]}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                return ""
            try:
                response = json.loads(result.stdout)
            except json.JSONDecodeError as e:
                print(f"JSON解析失败 (尝试 {attempt+1}/{max_retries}): {e}")
                print(f"原始输出: {result.stdout[:500]}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                return ""
            # 调试：打印完整返回
            if 'error' in response:
                print(f"LLM API错误 (尝试 {attempt+1}/{max_retries}): {response['error']}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                return ""
            # 打印 choices 长度
            choices = response.get('choices', [])
            print(f"LLM返回choices长度: {len(choices)}")
            # 如果choices为空，打印完整响应
            if not choices:
                print(f"LLM完整响应: {json.dumps(response, ensure_ascii=False)[:500]}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
            return choices[0].get('message', {}).get('content', '') if choices else ""
        except Exception as e:
            print(f"LLM调用失败 (尝试 {attempt+1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            return ""
    return ""

def get_daily_ranks(days_count=7):
    """获取日排名数据"""
    print("=== 获取日排名数据 ===")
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

def generate_llm_rankings(days, months):
    """使用LLM生成日榜和月榜"""
    print("\n=== 使用LLM生成日榜和月榜 ===")
    
    # 生成日榜
    if days:
        # 创建临时提示文件
        prompt_file = "llm_prompt_daily.txt"
        with open(prompt_file, 'w', encoding='utf-8') as f:
            f.write(f"请基于以下日榜数据生成一份清晰的排名文档：\n\n")
            f.write(f"{json.dumps(days, ensure_ascii=False, indent=2)}\n\n")
            f.write(f"要求：\n1. 移除敏感字\n2. 保留核心排名信息\n3. 输出Markdown格式\n")
        
        daily_content = call_llm_with_file(prompt_file)
        print(f"日榜内容长度: {len(daily_content)} 字符")
        
        # 保存日榜内容
        for day in days:
            if day['items']:
                filename = f"{day['period_key']}.md"
                filepath = os.path.join('rank-docs', 'day', filename)
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(f"# {day['period_key']} 日榜 Top100\n\n")
                    f.write(f"> 排名周期: {day['period_key']}\n\n")
                    f.write(daily_content)
                print(f"  生成: {filepath}")
        
        # 删除临时文件
        if os.path.exists(prompt_file):
            os.remove(prompt_file)
    
    # 生成月榜
    if months:
        # 创建临时提示文件
        prompt_file = "llm_prompt_monthly.txt"
        with open(prompt_file, 'w', encoding='utf-8') as f:
            f.write(f"请基于以下月榜数据生成一份清晰的排名文档：\n\n")
            f.write(f"{json.dumps(months, ensure_ascii=False, indent=2)}\n\n")
            f.write(f"要求：\n1. 移除敏感字\n2. 保留核心排名信息\n3. 输出Markdown格式\n")
        
        monthly_content = call_llm_with_file(prompt_file)
        print(f"月榜内容长度: {len(monthly_content)} 字符")
        
        # 保存月榜内容
        for month in months:
            if month['items']:
                filename = f"{month['period_key']}.md"
                filepath = os.path.join('rank-docs', 'month', filename)
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(f"# {month['period_key']} 月榜 Top100\n\n")
                    f.write(f"> 排名周期: {month['period_key']}\n\n")
                    f.write(monthly_content)
                print(f"  生成: {filepath}")
        
        # 删除临时文件
        if os.path.exists(prompt_file):
            os.remove(prompt_file)

# 执行
days = get_daily_ranks(7)
months = get_monthly_ranks(3)
generate_llm_rankings(days, months)

print("\n=== 完成 ===")
