"""
日志配置模块
============
"""
import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler

from config import LOGS_DIR


def setup_logger(name="campus_platform"):
    """
    配置日志
    同时输出到控制台和文件
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # 格式
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 控制台输出
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件输出（每日轮转，保留 7 天）
    log_file = LOGS_DIR / "campus.log"
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=7,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
