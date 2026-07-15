"""定时调度核心模块。

使用 schedule 库实现轻量级定时抓取，无需 Redis/Celery。
独立于 Streamlit 运行——通过 run_scheduler.py 启动后台进程。
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path

import schedule

from src.config import OUTPUT_DIR, load_scheduler_config, ensure_project_dirs
from src.collect import run_collection

logger = logging.getLogger("scheduler")

LOG_PATH = OUTPUT_DIR / "scheduler.log"


def setup_scheduler_logging() -> None:
    """配置调度器日志（同时输出到文件和控制台）。"""
    ensure_project_dirs()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_PATH, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def run_scheduled_collection() -> None:
    """执行一次定时抓取任务。"""
    config = load_scheduler_config()
    schedule_cfg = config.get("schedule", {})
    proxy_url = schedule_cfg.get("proxy_url") or None
    limit = schedule_cfg.get("limit_per_source", 10)

    logger.info("定时抓取开始 — limit=%d proxy=%s", limit, proxy_url)
    try:
        saved, errors = run_collection(
            limit_per_source=limit,
            proxy_url=proxy_url,
        )
        logger.info("定时抓取完成 — 新增 %d 条语料", len(saved))
        if errors:
            logger.warning("部分数据源失败: %s", errors)
    except Exception as exc:
        logger.error("定时抓取失败: %s", exc, exc_info=True)


def start_scheduler() -> None:
    """启动调度器主循环（阻塞）。"""
    setup_scheduler_logging()
    config = load_scheduler_config()
    schedule_cfg = config.get("schedule", {})

    interval = schedule_cfg.get("interval", "daily")
    time_str = schedule_cfg.get("time", "08:00")
    proxy_url = schedule_cfg.get("proxy_url") or None
    limit = schedule_cfg.get("limit_per_source", 10)

    # 配置定时任务
    if interval == "hourly":
        schedule.every().hour.at(":00").do(run_scheduled_collection)
    elif interval == "weekly":
        schedule.every().monday.at(time_str).do(run_scheduled_collection)
    else:  # daily
        schedule.every().day.at(time_str).do(run_scheduled_collection)

    logger.info(
        "调度器已启动 — interval=%s time=%s proxy=%s limit=%d",
        interval,
        time_str,
        proxy_url,
        limit,
    )
    logger.info("日志文件: %s", LOG_PATH)

    # 启动后立即执行一次（可选）
    # run_scheduled_collection()

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("调度器已停止（用户中断）")


def get_last_run_info() -> dict:
    """读取日志文件，获取最近一次运行信息（供 Streamlit 展示）。"""
    if not LOG_PATH.exists():
        return {"last_run": None, "last_result": "尚未运行过定时抓取"}

    lines = LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    if not lines:
        return {"last_run": None, "last_result": "日志为空"}

    # 找最近一次"定时抓取开始"和"定时抓取完成"
    last_start = None
    last_result = ""
    for line in reversed(lines):
        if "定时抓取完成" in line and not last_start:
            last_result = line
        if "定时抓取开始" in line:
            last_start = line
            break

    return {
        "last_run": last_start,
        "last_result": last_result or "最近一次定时抓取未找到记录",
        "log_lines": lines[-20:],  # 最近 20 行日志
    }
