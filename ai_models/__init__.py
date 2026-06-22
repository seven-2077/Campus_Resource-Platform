"""
AI 模型模块
============
统一导出所有 AI 相关组件。
"""
from .local_kb import LocalKnowledgeBase
from .prophet_model import ResourceForecaster
from .prompt_templates import get_qa_prompt, get_forecast_prompt, get_answer_without_data, SYSTEM_PROMPT
