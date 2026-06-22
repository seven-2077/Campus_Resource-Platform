"""
问卷数据导入模块
================
将结构化问卷数据（CSV/Excel）导入 SQLite。
"""
import pandas as pd
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def load_survey_csv(csv_path, db_conn):
    """
    导入问卷 CSV 数据到数据库
    
    参数
    ----
    csv_path : str
        CSV 文件路径
    db_conn : sqlite3.Connection
        数据库连接
    
    返回
    ----
    int : 导入的记录数
    """
    df = pd.read_csv(csv_path)
    df['imported_at'] = pd.Timestamp.now().isoformat()

    # 脱敏校验：确保不包含个人身份字段
    sensitive_fields = {'学号', '姓名', '手机', 'phone', 'name', 'student_id', 'email'}
    actual_fields = set(df.columns.str.lower())
    if sensitive_fields & actual_fields:
        logger.warning("问卷数据包含可能敏感字段，已自动跳过导入")
        logger.warning(f"敏感字段: {sensitive_fields & actual_fields}")
        return 0

    df.to_sql('survey_results', db_conn, if_exists='append', index=False)
    logger.info(f"成功导入 {len(df)} 条问卷记录")
    return len(df)


def load_survey_excel(excel_path, db_conn, sheet_name=0):
    """
    导入问卷 Excel 数据到数据库
    """
    df = pd.read_excel(excel_path, sheet_name=sheet_name)
    df['imported_at'] = pd.Timestamp.now().isoformat()

    # 脱敏校验
    sensitive_fields = {'学号', '姓名', '手机', 'phone', 'name', 'student_id', 'email'}
    actual_fields = set(df.columns.str.lower())
    if sensitive_fields & actual_fields:
        logger.warning("问卷数据包含可能敏感字段，已自动跳过导入")
        return 0

    df.to_sql('survey_results', db_conn, if_exists='append', index=False)
    logger.info(f"成功导入 {len(df)} 条问卷记录")
    return len(df)
