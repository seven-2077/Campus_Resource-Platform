"""
数据处理模块
============
数据清洗、特征工程、SQLite 数据库读写封装。
"""
import sqlite3
import logging
from datetime import datetime, timedelta

import pandas as pd
import numpy as np

from config import DB_PATH

logger = logging.getLogger(__name__)


# ==================== 数据库连接 ====================

def get_connection(db_path=None):
    """获取数据库连接"""
    path = db_path or DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_database(conn=None):
    """
    初始化数据库表结构
    ===================
    如果表不存在则创建。
    """
    if conn is None:
        conn = get_connection()

    conn.executescript("""
        -- 图书馆座位占用表
        CREATE TABLE IF NOT EXISTS seat_occupancy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            date TEXT NOT NULL,
            hour INTEGER NOT NULL,
            weekday INTEGER NOT NULL,
            floor TEXT NOT NULL,
            area TEXT NOT NULL,
            total_seats INTEGER NOT NULL,
            occupied INTEGER NOT NULL,
            available INTEGER NOT NULL,
            occupancy_rate REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_seat_time ON seat_occupancy(timestamp);
        CREATE INDEX IF NOT EXISTS idx_seat_floor ON seat_occupancy(floor);

        -- 教室占用表
        CREATE TABLE IF NOT EXISTS classroom (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            date TEXT NOT NULL,
            building TEXT NOT NULL,
            room TEXT NOT NULL,
            capacity INTEGER NOT NULL,
            is_free INTEGER NOT NULL,
            current_status TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_classroom_time ON classroom(timestamp);
        CREATE INDEX IF NOT EXISTS idx_classroom_building ON classroom(building);

        -- 问卷结果表
        CREATE TABLE IF NOT EXISTS survey_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            imported_at TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- 问答日志表
        CREATE TABLE IF NOT EXISTS qa_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            source TEXT NOT NULL,
            cost REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- 本地词库命中统计表
        CREATE TABLE IF NOT EXISTS local_kb_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT UNIQUE NOT NULL,
            hit_count INTEGER DEFAULT 0,
            last_hit TIMESTAMP
        );
    """)
    conn.commit()
    logger.info("数据库表结构初始化完成")


# ==================== 数据清洗 ====================

def clean_seat_data(df):
    """
    座位数据清洗
    ============
    1. 去重
    2. 缺失值填充
    3. 异常值过滤
    4. 日期特征列构造
    """
    if df.empty:
        return df

    df = df.copy()

    # 1. 去重
    df = df.drop_duplicates(subset=['timestamp', 'floor', 'area'])

    # 2. 缺失值处理
    df['total_seats'] = df['total_seats'].fillna(0).astype(int)
    df['occupied'] = df['occupied'].fillna(0).astype(int)
    df['available'] = df['total_seats'] - df['occupied']

    # 3. 异常值过滤
    df = df[(df['occupancy_rate'] >= 0) & (df['occupancy_rate'] <= 1.0)]
    df = df[df['total_seats'] > 0]

    # 4. 日期特征列
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['date'] = df['timestamp'].dt.date.astype(str)
    df['hour'] = df['timestamp'].dt.hour
    df['weekday'] = df['timestamp'].dt.weekday

    return df


def clean_classroom_data(df):
    """教室数据清洗"""
    if df.empty:
        return df

    df = df.copy()
    df = df.drop_duplicates(subset=['timestamp', 'building', 'room'])
    df['capacity'] = df['capacity'].fillna(0).astype(int)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['date'] = df['timestamp'].dt.date.astype(str)

    return df


# ==================== 数据写入 ====================

def write_seat_records(records, conn=None):
    """
    写入座位爬取记录到数据库
    records: list[dict] 或 DataFrame
    """
    if conn is None:
        conn = get_connection()

    df = pd.DataFrame(records) if isinstance(records, list) else records
    df = clean_seat_data(df)

    if df.empty:
        return 0

    df.to_sql('seat_occupancy', conn, if_exists='append', index=False)
    conn.commit()
    logger.info(f"写入 {len(df)} 条座位记录")
    return len(df)


def write_classroom_records(records, conn=None):
    """写入教室爬取记录到数据库"""
    if conn is None:
        conn = get_connection()

    df = pd.DataFrame(records) if isinstance(records, list) else records
    df = clean_classroom_data(df)

    if df.empty:
        return 0

    df.to_sql('classroom', conn, if_exists='append', index=False)
    conn.commit()
    logger.info(f"写入 {len(df)} 条教室记录")
    return len(df)


# ==================== 特征工程 ====================

def build_hourly_aggregation(conn=None):
    """
    构建小时级聚合特征
    用于 Prophet 时序预测的输入数据
    """
    if conn is None:
        conn = get_connection()

    query = """
    SELECT
        date,
        hour,
        floor,
        AVG(occupancy_rate) as avg_rate,
        MAX(occupancy_rate) as peak_rate,
        MIN(occupancy_rate) as min_rate,
        COUNT(*) as record_count
    FROM seat_occupancy
    WHERE date >= date('now', '-30 days')
    GROUP BY date, hour, floor
    ORDER BY date, hour, floor
    """
    return pd.read_sql(query, conn)


def build_daily_aggregation(conn=None):
    """构建日级聚合特征"""
    if conn is None:
        conn = get_connection()

    query = """
    SELECT
        date,
        weekday,
        AVG(occupancy_rate) as avg_daily_rate,
        MAX(occupancy_rate) as peak_daily_rate,
        SUM(occupied) as total_occupied
    FROM seat_occupancy
    WHERE date >= date('now', '-60 days')
    GROUP BY date
    ORDER BY date
    """
    return pd.read_sql(query, conn)


def get_latest_status(conn=None):
    """获取各楼层最新占用状态"""
    if conn is None:
        conn = get_connection()

    query = """
    SELECT s1.*
    FROM seat_occupancy s1
    INNER JOIN (
        SELECT floor, MAX(timestamp) as max_time
        FROM seat_occupancy
        GROUP BY floor
    ) s2 ON s1.floor = s2.floor AND s1.timestamp = s2.max_time
    ORDER BY s1.floor
    """
    return pd.read_sql(query, conn)
