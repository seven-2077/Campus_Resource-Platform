"""
📊 资源总览页面
================
展示图书馆各楼层占用率、空闲教室数量等实时数据。
"""
import streamlit as st
import pandas as pd
from datetime import datetime

from data_pipeline import get_connection, get_latest_status


def show():
    st.title("📊 校园资源总览")

    conn = get_connection()

    # ===== 1. 图书馆当前占用概览 =====
    st.subheader("🏛️ 图书馆各楼层实时占用率")

    df = None
    try:
        df = get_latest_status(conn)
    except Exception as e:
        st.warning(f"读取数据失败: {e}")

    if df is not None and not df.empty:
        # 指标卡片
        cols = st.columns(len(df))
        for i, (_, row) in enumerate(df.iterrows()):
            with cols[i]:
                rate = row['occupancy_rate']
                delta_text = f"剩余{row['available']}/{row['total_seats']}"
                st.metric(
                    label=f"🏛️ {row['floor']}层 {row['area']}",
                    value=f"{rate:.0%}",
                    delta=delta_text,
                    delta_color="inverse",
                )

        # 占用率柱状图
        st.markdown("##### 各楼层占用率对比")
        chart_df = df[['floor', 'occupancy_rate']].set_index('floor')
        chart_df.columns = ['占用率']
        st.bar_chart(chart_df, height=300, use_container_width=True)

    else:
        st.info("暂无实时数据。请先配置爬虫目标或导入模拟数据。")
        # 显示模拟数据演示
        st.markdown("**演示数据（开发阶段使用）**")
        demo_data = pd.DataFrame({
            'floor': ['1F', '2F', '3F', '4F'],
            'occupancy_rate': [0.75, 0.82, 0.65, 0.45],
            'available': [50, 36, 70, 88],
            'total_seats': [200, 200, 200, 160],
            'area': ['自习区', '自习区', '阅览区', '静音区'],
        })
        st.dataframe(demo_data, use_container_width=True)

    # ===== 2. 本周历史趋势 =====
    st.markdown("---")
    st.subheader("📈 本周占用率趋势")

    try:
        query = """
        SELECT date, hour, AVG(occupancy_rate) as rate
        FROM seat_occupancy
        WHERE date >= date('now', '-7 days')
        GROUP BY date, hour
        ORDER BY date, hour
        """
        trend_df = pd.read_sql(query, conn)

        if not trend_df.empty:
            trend_df['ds'] = pd.to_datetime(trend_df['date'] + ' ' + trend_df['hour'].astype(str) + ':00')
            trend_chart = trend_df.set_index('ds')[['rate']]
            st.line_chart(trend_chart, height=300)
        else:
            st.info("暂无历史趋势数据")
    except Exception as e:
        st.info(f"暂无历史趋势数据: {e}")

    conn.close()

    st.markdown("---")
    st.caption(f"🕐 数据更新时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
