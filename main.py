"""
Streamlit 入口文件
==================
运行方式：streamlit run main.py
"""
import sys
from pathlib import Path

# 将项目根目录加入 Python 路径
ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
from datetime import datetime

from utils.logger import setup_logger
from data_pipeline import get_connection, get_latest_status, init_database

# 初始化日志
logger = setup_logger()

# ===== 页面配置 =====
st.set_page_config(
    page_title="校园学习资源平台",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ===== 侧边栏导航 =====
st.sidebar.markdown("# 🎓 校园学习资源平台")
st.sidebar.markdown("---")

# 导航按钮
pages = {
    "🏠 主页": "home",
    "📊 资源总览": "overview",
    "📈 时序预测": "forecast",
    "💬 智能问答": "qa",
    "📋 调研报告": "report",
}

if "current_page" not in st.session_state:
    st.session_state.current_page = "home"

for label, page_id in pages.items():
    if st.sidebar.button(
        label,
        use_container_width=True,
        type="secondary" if st.session_state.current_page != page_id else "primary",
    ):
        st.session_state.current_page = page_id
        st.rerun()

st.sidebar.markdown("---")
st.sidebar.markdown(f"🕐 数据更新时间：{datetime.now().strftime('%m月%d日 %H:%M')}")
st.sidebar.markdown("---")
st.sidebar.markdown("### ℹ️ 关于本项目")
st.sidebar.markdown("""
兰州大学大学生创新训练计划项目

**校园学习资源使用分析与智能回答平台**

- 缓存 API 调用，降低使用成本
- 数据每日自动更新
- 预测未来 7 天资源占用趋势
""")

# ===== 页面路由 =====
def show_home():
    st.title("🏠 校园学习资源平台")
    st.markdown("---")

    # 4 个核心指标卡片
    init_database()
    conn = get_connection()
    df_status = get_latest_status(conn)
    conn.close()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if not df_status.empty:
            avg_rate = df_status['occupancy_rate'].mean()
            st.metric("📚 图书馆平均占用率", f"{avg_rate:.0%}")
        else:
            st.metric("📚 图书馆平均占用率", "暂无数据")

    with col2:
        st.metric("🏛️ 覆盖区域", "图书馆 + 教学楼")

    with col3:
        st.metric("📈 AI 预测", "未来 7 天")

    with col4:
        st.metric("💬 智能问答", "本地词库 + API")

    st.markdown("---")

    st.markdown("""
    ### 平台功能导航

    | 功能模块 | 说明 |
    |---------|------|
    | 📊 **资源总览** | 查看图书馆各楼层占用率、空闲教室实时状态 |
    | 📈 **时序预测** | 基于 Prophet 模型预测未来 7 天资源占用趋势 |
    | 💬 **智能问答** | 用自然语言查询资源状态，三级问答引擎 |
    | 📋 **调研报告** | 校园学习资源使用情况调研数据分析 |

    ### 快速开始
    点击左侧导航栏进入各功能模块。
    """)

    # 显示常见问题（从本地词库读取）
    try:
        from ai_models.local_kb import LocalKnowledgeBase
        kb = LocalKnowledgeBase()
        hot_qs = kb.export_for_frontend()

        if hot_qs:
            st.markdown("---")
            st.markdown("### 🔥 常见问题")
            for item in hot_qs:
                with st.expander(f"💬 {item['question']}"):
                    st.write(item['answer'])
    except Exception:
        pass


def show_overview():
    from frontend.pages.overview import show as show_overview_page
    show_overview_page()


def show_forecast():
    from frontend.pages.forecast import show as show_forecast_page
    show_forecast_page()


def show_qa():
    from frontend.pages.qa import show as show_qa_page
    show_qa_page()


def show_report():
    from frontend.pages.report import show as show_report_page
    show_report_page()


# ===== 路由分发 =====
page_map = {
    "home": show_home,
    "overview": show_overview,
    "forecast": show_forecast,
    "qa": show_qa,
    "report": show_report,
}

page_func = page_map.get(st.session_state.current_page, show_home)
page_func()
