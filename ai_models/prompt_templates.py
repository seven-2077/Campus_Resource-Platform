"""
Prompt 模板管理模块
====================
所有 DeepSeek API 的 Prompt 集中维护，便于调优。
"""

# ===== 系统角色设定 =====
SYSTEM_PROMPT = """你是一个兰州大学校园学习资源智能助手。
你的职责是帮助学生快速了解图书馆座位、自习室、空闲教室等校园学习资源的使用情况。

回答原则：
1. 必须基于提供的实时数据回答，不编造信息。
2. 用自然口语化的中文回答，适合大学生理解。
3. 如果数据中包含具体数字，请引用。
4. 如果数据不足以回答问题，请明确说明"目前暂无该方面数据"。
5. 可以基于数据给出建议（如"建议下午2点后前往"）。
"""


def get_qa_prompt(context, question):
    """
    标准问答 Prompt
    ===============

    参数
    ----
    context : str
        检索到的相关上下文文本
    question : str
        用户的原始问题
    """
    return f"""### 实时数据：
{context}

### 学生问题：
{question}

### 回答：
"""


def get_forecast_prompt(forecast_data, question):
    """
    预测结果解释 Prompt
    ====================
    将 Prophet 的数值预测结果转为自然语言解释。

    参数
    ----
    forecast_data : dict
        Prophet 预测的关键指标
    question : str
        用户的原始问题
    """
    return f"""### 预测数据如下：
- 预测时间范围：未来 {forecast_data.get('period', 7)} 天
- 预测平均占用率：{forecast_data.get('avg_forecast', 0):.0%}
- 最高峰时段：{forecast_data.get('peak_time', '暂无')}（预计占用率 {forecast_data.get('peak_rate', 0):.0%}）
- 最空闲时段：{forecast_data.get('low_time', '暂无')}（预计占用率 {forecast_data.get('low_rate', 0):.0%}）

### 学生问题：
{question}

### 回答要求：
向学生用通俗语言解释这些预测结果，给出具体建议（什么时间段去最好）。
"""


def get_answer_without_data(question):
    """
    无数据时的兜底回答
    ====================
    当 RAG 检索不到相关内容且本地词库未命中时使用。
    避免 LLM 编造数据。
    """
    return (
        f"关于「{question}」，目前暂无该方面的实时数据。"
        f"建议你前往「资源总览」页面查看当前已有数据，"
        f"或提供更具体的关键词（如具体教学楼、时间段等）重新查询。"
    )
