"""
💬 智能问答页面
================
集成三级问答漏斗：本地词库 → RAG 检索 → DeepSeek API。
"""
import streamlit as st
from datetime import datetime

from ai_models.rag_engine import RAGEngine
from ai_models.local_kb import LocalKnowledgeBase


def show():
    st.title("💬 智能问答助手")

    st.markdown("""
    输入你想了解的资源信息，我会基于实时数据为你解答。
    支持的问题类型：

    - 🏛️ **实时查询**："现在图书馆哪儿有空座位？"
    - 📈 **趋势预测**："明天什么时间段人最少？"
    - 📚 **使用建议**："期末考试周我应该去哪儿自习？"
    """)

    # ===== 初始化 RAG 引擎 =====
    if "rag_engine" not in st.session_state:
        st.session_state.rag_engine = RAGEngine()

    if "qa_history" not in st.session_state:
        st.session_state.qa_history = []

    # ===== 显示历史对话 =====
    chat_container = st.container()
    with chat_container:
        for item in st.session_state.qa_history:
            with st.chat_message("user"):
                st.write(item["question"])
            with st.chat_message("assistant"):
                st.write(item["answer"])
                # 显示回答来源
                source_tag = {
                    "local_kb": "🟢 本地词库",
                    "rag": "🔵 知识检索",
                    "deepseek_api": "🟣 AI 生成",
                    "fallback": "⚪ 提示信息",
                }.get(item["source"], "未知")
                st.caption(f"来源：{source_tag}")

                # 统计累计节省
                if "total_saved" not in st.session_state:
                    st.session_state.total_saved = 0
                    st.session_state.local_hits = 0
                if item["source"] in ("local_kb", "rag"):
                    st.session_state.total_saved += 1
                    st.session_state.local_hits += 1

    # ===== 输入框 =====
    if query := st.chat_input("输入你的问题，例如：现在图书馆哪儿还有空座位？"):
        # 显示用户问题
        with st.chat_message("user"):
            st.write(query)

        # 获取回答
        with st.chat_message("assistant"):
            with st.spinner("正在查询..."):
                result = st.session_state.rag_engine.answer(query)

            st.write(result["answer"])

            source_tag = {
                "local_kb": "🟢 本地词库",
                "rag": "🔵 知识检索",
                "deepseek_api": "🟣 AI 生成",
                "fallback": "⚪ 提示信息",
            }.get(result["source"], "未知")
            st.caption(f"来源：{source_tag} | 预估成本：{result['cost']:.4f} 元")

        # 记录历史
        st.session_state.qa_history.append({
            "question": query,
            "answer": result["answer"],
            "source": result["source"],
        })

    # ===== 侧边信息 =====
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 💡 问答节省统计")

    if "total_saved" in st.session_state:
        total = len(st.session_state.qa_history)
        saved = st.session_state.total_saved
        rate = saved / max(total, 1) * 100
        st.sidebar.metric("🟢 本地命中节省", f"{rate:.0f}%")
        st.sidebar.metric("💬 总问答次数", total)
        st.sidebar.caption(f"其中 {saved} 次由本地词库/检索直接回答，零 API 成本")

    # ===== 常见问题 =====
    st.markdown("---")
    st.markdown("### 🔥 常见问题（点击可直接查看答案）")

    try:
        kb = LocalKnowledgeBase()
        hot_qs = kb.export_for_frontend()

        for item in hot_qs:
            with st.expander(f"💬 {item['question']}"):
                st.write(item['answer'])
    except Exception:
        st.info("常见问题加载中...")

    st.markdown("---")
    st.caption(f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M')} | 每日 API 限额：100 次")
