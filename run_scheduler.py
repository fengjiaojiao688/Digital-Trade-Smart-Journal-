#!/usr/bin/env python
"""数字贸易规则智能期刊 — 定时调度器入口脚本。

独立运行，定时自动抓取数据源并保存到语料库。

用法:
    python run_scheduler.py

配置文件:
    config/scheduler.yaml  — 抓取频率、时间、代理等配置
    .env                    — DeepSeek API key（可选，定时抓取不需要 LLM）

按 Ctrl+C 停止调度器。
"""

import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.scheduler import start_scheduler

if __name__ == "__main__":
    start_scheduler()
