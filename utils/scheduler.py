"""
定时任务模块
============
使用 APScheduler 管理每日爬虫定时任务。
"""
import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from data_collection import run_seat_crawl, run_classroom_crawl
from data_pipeline import (get_connection, write_seat_records,
                           write_classroom_records, init_database)

logger = logging.getLogger(__name__)


def job_seat_crawl():
    """定时任务：爬取图书馆座位数据并入库"""
    logger.info("[定时任务] 开始爬取座位数据")
    try:
        records = run_seat_crawl()
        if records:
            conn = get_connection()
            write_seat_records(records, conn)
            conn.close()
            logger.info(f"[定时任务] 座位数据爬取完成，共 {len(records)} 条")
        else:
            logger.warning("[定时任务] 未爬取到座位数据")
    except Exception as e:
        logger.error(f"[定时任务] 座位爬取失败: {e}")


def job_classroom_crawl():
    """定时任务：爬取空闲教室数据并入库"""
    logger.info("[定时任务] 开始爬取教室数据")
    try:
        records = run_classroom_crawl()
        if records:
            conn = get_connection()
            write_classroom_records(records, conn)
            conn.close()
            logger.info(f"[定时任务] 教室数据爬取完成，共 {len(records)} 条")
        else:
            logger.warning("[定时任务] 未爬取到教室数据")
    except Exception as e:
        logger.error(f"[定时任务] 教室爬取失败: {e}")


def start_scheduler():
    """
    启动定时任务调度器
    每日 8:00、14:00、20:00 各执行一次爬取
    """
    scheduler = BackgroundScheduler()
    scheduler._logger = logger  # 使用统一日志

    scheduler.add_job(
        job_seat_crawl,
        CronTrigger(hour=8, minute=0),
        id="seat_morning",
        name="座位数据-早间爬取",
        misfire_grace_time=300,
    )
    scheduler.add_job(
        job_seat_crawl,
        CronTrigger(hour=14, minute=0),
        id="seat_afternoon",
        name="座位数据-午后爬取",
        misfire_grace_time=300,
    )
    scheduler.add_job(
        job_seat_crawl,
        CronTrigger(hour=20, minute=0),
        id="seat_evening",
        name="座位数据-晚间爬取",
        misfire_grace_time=300,
    )
    scheduler.add_job(
        job_classroom_crawl,
        CronTrigger(hour=7, minute=30),
        id="classroom_morning",
        name="教室数据-早间爬取",
        misfire_grace_time=300,
    )
    scheduler.add_job(
        job_classroom_crawl,
        CronTrigger(hour=12, minute=0),
        id="classroom_noon",
        name="教室数据-午间爬取",
        misfire_grace_time=300,
    )

    scheduler.start()
    logger.info("定时任务调度器已启动（每日 8:00/14:00/20:00 爬取座位，7:30/12:00 爬取教室）")

    return scheduler


if __name__ == "__main__":
    # 测试定时任务
    from utils.logger import setup_logger
    setup_logger()

    init_database()
    scheduler = start_scheduler()

    try:
        import time
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        scheduler.shutdown()
        logger.info("定时任务已关闭")
