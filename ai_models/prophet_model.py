"""
Prophet 时序预测模块
=====================
基于 Facebook Prophet 进行学习资源占用率的短期预测。
全部在 CPU 上运行，无需 GPU。
"""
import logging
from datetime import datetime, timedelta

import pandas as pd
import numpy as np

from config import PROPHET_CONFIG
from data_pipeline import get_connection

logger = logging.getLogger(__name__)


class ResourceForecaster:
    """资源时序预测器"""

    def __init__(self):
        self.model = None
        self.forecast = None
        self.is_trained = False

    def prepare_data(self, conn=None, floor=None):
        """
        准备 Prophet 训练数据
        Prophet 需要两列：ds（时间戳）、y（数值）
        
        返回 DataFrame 格式:
        - ds: datetime
        - y: float（占用率百分比 0-100）
        """
        if conn is None:
            conn = get_connection()

        # 时间范围：最近 30 天
        since_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

        query = """
        SELECT timestamp, occupancy_rate, floor
        FROM seat_occupancy
        WHERE date >= ?
        """
        params = [since_date]

        if floor:
            query += " AND floor = ?"
            params.append(floor)

        query += " ORDER BY timestamp"
        df = pd.read_sql(query, conn, params=params)

        if df.empty:
            logger.warning("无历史数据可用于模型训练")
            return pd.DataFrame()

        # Prophet 格式：ds 和 y
        df['ds'] = pd.to_datetime(df['timestamp'])
        df['y'] = df['occupancy_rate'] * 100  # 转为百分比

        # 按小时聚合
        prophet_df = df.resample('1H', on='ds').agg({
            'y': 'mean',
            'floor': 'first'
        }).dropna().reset_index()

        logger.info(f"Prophet 训练数据准备完成: {len(prophet_df)} 条记录")
        return prophet_df

    def train(self, prophet_df):
        """
        训练 Prophet 模型
        
        参数说明
        --------
        - weekly_seasonality: 开启周周期（捕捉工作日 vs 周末差异）
        - daily_seasonality: 开启日周期（捕捉上午/下午/晚上差异）
        - seasonality_mode: 乘法模式，适合绝对值波动场景
        - changepoint_prior_scale: 趋势灵活度
        - seasonality_prior_scale: 季节效应强度
        """
        from prophet import Prophet

        config = PROPHET_CONFIG
        self.model = Prophet(
            yearly_seasonality=config.get('yearly_seasonality', False),
            weekly_seasonality=config.get('weekly_seasonality', True),
            daily_seasonality=config.get('daily_seasonality', True),
            seasonality_mode=config.get('seasonality_mode', 'multiplicative'),
            changepoint_prior_scale=config.get('changepoint_prior_scale', 0.05),
            seasonality_prior_scale=config.get('seasonality_prior_scale', 10.0),
        )

        # 添加中国节假日（考试周、假期等特殊日期）
        self.model.add_country_holidays(country_name='CN')

        self.model.fit(prophet_df[['ds', 'y']])
        self.is_trained = True
        logger.info("Prophet 模型训练完成")

    def predict(self, periods=168):
        """
        预测未来 N 小时
        
        参数
        ----
        periods : int
            预测周期数（小时），168 = 7 天
        
        返回
        ----
        DataFrame: 包含 ds, yhat, yhat_lower, yhat_upper
        """
        if not self.is_trained or self.model is None:
            raise RuntimeError("模型未训练，请先调用 train()")

        future = self.model.make_future_dataframe(
            periods=periods, freq='1H'
        )
        self.forecast = self.model.predict(future)

        logger.info(f"Prophet 预测完成: 未来 {periods} 小时")
        return self.forecast

    def get_peak_hours(self, days=7):
        """
        提取未来 N 天的高峰/低谷时段
        
        返回
        ----
        dict: {
            'peak_time': 高峰时间,
            'peak_rate': 高峰占用率,
            'low_time': 低谷时间,
            'low_rate': 低谷占用率,
            'avg_forecast': 平均预测值,
            'period': days,
        }
        """
        if self.forecast is None:
            return {}

        now = pd.Timestamp.now()
        future_only = self.forecast[self.forecast['ds'] >= now].copy()
        future_only = future_only.head(days * 24)

        if future_only.empty:
            return {}

        peak_row = future_only.loc[future_only['yhat'].idxmax()]
        low_row = future_only.loc[future_only['yhat'].idxmin()]

        return {
            'peak_time': peak_row['ds'].strftime('%m月%d日 %H:%M'),
            'peak_rate': peak_row['yhat'] / 100,
            'low_time': low_row['ds'].strftime('%m月%d日 %H:%M'),
            'low_rate': low_row['yhat'] / 100,
            'avg_forecast': future_only['yhat'].mean() / 100,
            'period': days,
        }

    def get_future_df(self):
        """获取预测结果的 DataFrame（含历史拟合 + 未来预测）"""
        return self.forecast

    @staticmethod
    def train_and_predict(conn=None, floor=None, periods=168):
        """
        一键训练 + 预测（便捷方法）
        """
        forecaster = ResourceForecaster()
        prophet_df = forecaster.prepare_data(conn, floor)

        if prophet_df.empty:
            return None, None

        forecaster.train(prophet_df)
        forecast = forecaster.predict(periods)
        summary = forecaster.get_peak_hours(days=periods // 24)

        return forecast, summary
