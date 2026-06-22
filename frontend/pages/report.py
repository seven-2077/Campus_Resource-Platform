"""
📋 调研报告页面
================
展示校园学习资源使用情况调研问卷的分析结果。
"""
import streamlit as st
import pandas as pd
from datetime import datetime

from data_pipeline import get_connection


def show():
    st.title("📋 校园学习资源调研报告")

    st.markdown("""
    本报告基于面向兰州大学全校学生的调研问卷数据，分析学生学习资源使用习惯、痛点和优化建议。
    """)

    # ===== 报告概览 =====
    col1, col2, col3 = st.columns(3)
    conn = get_connection()

    try:
        df_survey = pd.read_sql("SELECT * FROM survey_results", conn)

        with col1:
            st.metric("📝 问卷总份数", len(df_survey))

        with col2:
            st.metric("📅 调研时间", "2026年3月-4月")

        with col3:
            st.metric("🎯 覆盖人群", "全校本科生")

    except Exception:
        st.info("💡 问卷数据尚未导入。请通过 `survey_loader.py` 导入 CSV 或 Excel 问卷数据。")
        st.markdown("""
        ```bash
        cd campus_resource_platform
        python -c "from data_collection.survey_loader import load_survey_csv; \\
                    from data_pipeline import get_connection, init_database; \\
                    conn = get_connection(); \\
                    init_database(conn); \\
                    load_survey_csv('path/to/survey.csv', conn)"
        ```
        """)
        df_survey = pd.DataFrame()

    conn.close()

    st.markdown("---")

    # ===== 报告正文框架 =====
    st.subheader("📑 报告内容框架")

    sections = [
        ("1. 调研背景与方法", "了解学生当前获取学习资源信息的渠道、频率和满意度。"),
        ("2. 学生自习行为分析", "分析学生偏好的自习场所、高峰时段、平均自习时长等行为特征。"),
        ("3. 资源使用痛点", "统计学生在使用资源时遇到的主要问题，包括查询不便、高峰期拥挤等。"),
        ("4. 资源使用规律（数据驱动）", "结合爬虫数据和问卷数据，分析各场所的资源使用规律和热度分布。"),
        ("5. 优化建议", "基于分析结果，提出分时段开放策略、高峰期疏导方案、信息展示优化等建议。"),
    ]

    for title, desc in sections:
        with st.expander(title):
            st.write(desc)

    # ===== 如果已有问卷数据，展示分析图表 =====
    if not df_survey.empty:
        st.markdown("---")
        st.subheader("📊 问卷数据分析")

        # 检查是否有惯用字段
        if 'preferred_location' in df_survey.columns:
            st.markdown("##### 学生最常去的自习场所")
            loc_counts = df_survey['preferred_location'].value_counts()
            st.bar_chart(loc_counts)

        if 'time_slot' in df_survey.columns:
            st.markdown("##### 高峰时段分布")
            time_counts = df_survey['time_slot'].value_counts().sort_index()
            st.line_chart(time_counts)

        # 显示原始数据预览
        with st.expander("📄 查看原始数据预览"):
            st.dataframe(df_survey.head(20), use_container_width=True)

    st.markdown("---")
    st.caption(f"🕐 报告更新时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}")
