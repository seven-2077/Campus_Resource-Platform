"""
📈 时序预测页面
================
基于 Prophet 模型预测未来 7 天图书馆座位占用趋势。
"""
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta

from data_pipeline import get_connection
from ai_models.prophet_model import ResourceForecaster


def show():
    st.title("📈 资源使用时序预测")

    st.markdown("""
    基于 **Facebook Prophet** 模型，根据历史数据预测未来学习资源占用趋势。
    模型自动捕捉周期规律（日/周）和节假日效应。
    """)

    # ===== 参数选择 =====
    col1, col2 = st.columns([1, 1])
    with col1:
        days = st.slider("预测未来天数", min_value=1, max_value=14, value=7)
    with col2:
        floor = st.selectbox("选择楼层", options=["全部楼层", "1F", "2F", "3F", "4F"])

    floor_param = None if floor == "全部楼层" else floor

    st.markdown("---")

    # ===== 训练与预测 =====
    periods = days * 24  # 每小时一个点

    with st.spinner(f"正在训练 Prophet 模型并预测未来 {days} 天..."):
        conn = get_connection()
        forecast, summary = ResourceForecaster.train_and_predict(
            conn=conn, floor=floor_param, periods=periods
        )
        conn.close()

    if forecast is None or summary is None:
        st.warning("⚠️ 历史数据不足，无法生成预测。请先积累至少 2 周数据后再试。")
        st.info("当前处于开发阶段，请先配置爬虫并运行一段时间后查看预测。")
        return

    # ===== 预测摘要卡片 =====
    st.subheader("📊 预测摘要")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("📈 平均预测占用率", f"{summary['avg_forecast']:.0%}")
    with c2:
        peak_text = f"{summary['peak_time']} ({summary['peak_rate']:.0%})"
        st.metric("🔴 预计高峰时段", peak_text)
    with c3:
        low_text = f"{summary['low_time']} ({summary['low_rate']:.0%})"
        st.metric("🟢 预计空闲时段", low_text)

    # ===== 预测图表 =====
    st.subheader("📉 预测趋势图")

    fig, ax = plt.subplots(figsize=(12, 4))
    now = pd.Timestamp.now()

    # 历史拟合 + 未来预测
    forecast_plot = forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].copy()

    ax.plot(forecast_plot['ds'], forecast_plot['yhat'],
            color='#1f77b4', label='预测值', linewidth=1.5)
    ax.fill_between(
        forecast_plot['ds'],
        forecast_plot['yhat_lower'],
        forecast_plot['yhat_upper'],
        alpha=0.2, color='#1f77b4', label='置信区间'
    )

    # 标记预测起点
    ax.axvline(x=now, color='red', linestyle='--', alpha=0.5, label='当前时间')

    ax.set_xlabel('时间')
    ax.set_ylabel('占用率 (%)')
    ax.set_title(f'未来 {days} 天图书馆占用率预测')
    ax.legend(loc='best')
    ax.grid(alpha=0.3)

    st.pyplot(fig)

    # ===== 预测分时段建议 =====
    st.markdown("---")
    st.subheader("💡 建议")

    avg_rate = summary['avg_forecast']
    if avg_rate < 0.5:
        st.success("✅ 预计未来几天图书馆整体较为宽松，适合前往自习。")
    elif avg_rate < 0.75:
        st.warning("⚠️ 预计未来几天图书馆占用率中等，建议错开高峰时段（10:00-15:00）前往。")
    else:
        st.error("🔴 预计未来几天图书馆较为拥挤，建议优先考虑教学楼空闲教室。")

    st.markdown(f"**最佳时段**：{summary.get('low_time', '暂无')}，占用率仅 {summary['low_rate']:.0%}")
    st.markdown("---")
    st.caption(f"🕐 模型更新时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
