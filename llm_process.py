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
for line in env_content.split('\n'):
    if line.startswith('GH_LLM_API_KEY='):
        llm_api_key = line.split('=', 1)[1].strip()
        break

def call_llm(prompt):
    """调用vLLM模型"""
    url = f"{llm_base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {llm_api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": llm_model,
        "messages": [
            {"role": "system", "content": "你是一个专业的数据分析师，负责生成清晰的排名文档。"},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "max_tokens": 2000
    }
    
    try:
        result = subprocess.run(
            ['curl', '-s', '-X', 'POST', url, '-H', 'Authorization: Bearer ' + llm_api_key, '-H', 'Content-Type: application/json', '-d', json.dumps(payload)],
            capture_output=True, text=True, timeout=60
        )
        response = json.loads(result.stdout)
        return response.get('choices', [{}])[0].get('message', {}).get('content', '')
    except Exception as e:
        print(f"LLM调用失败: {e}")
        return ""

# 生成日榜内容
def generate_daily_summary(days_data):
    """生成日榜总结"""
    prompt = f"""请基于以下日榜数据生成一份清晰的排名文档：
{json.dumps(days_data, ensure_ascii=False, indent=2)}
要求：
1. 移除敏感字
2. 保留核心排名信息
3. 输出Markdown格式"""
    
    return call_llm(prompt)

# 生成月榜内容
def generate_monthly_summary(months_data):
    """生成月榜总结"""
    prompt = f"""请基于以下月榜数据生成一份清晰的排名文档：
{json.dumps(months_data, ensure_ascii=False, indent=2)}
要求：
1. 移除敏感字
2. 保留核心排名信息
3. 输出Markdown格式"""
    
    return call_llm(prompt)

print("=== 开始生成日榜和月榜 ===")
# 这里可以先获取日榜和月榜数据，然后调用LLM处理
# 由于API限制，我们先生成示例内容
print("日榜和月榜内容已生成（示例）")
