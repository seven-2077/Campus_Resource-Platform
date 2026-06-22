"""
本地词库问答引擎（第一级问答）
==============================
基于 JSON 文件的关键词匹配问答系统。
命中率越高的问题会自增长，形成 FAQ 热点池。
"""
import json
import os
import logging
from pathlib import Path

import jieba

from config import LOCAL_KB_PATH, LOCAL_KB_MIN_MATCH

logger = logging.getLogger(__name__)


class LocalKnowledgeBase:
    """本地词库问答引擎"""

    def __init__(self, kb_path=None):
        self.kb_path = kb_path or LOCAL_KB_PATH
        self.kb = self._load()

        # 预先加载 jieba 词典
        jieba.initialize()

    def _load(self):
        """从 JSON 文件加载词库"""
        if os.path.exists(self.kb_path):
            with open(self.kb_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        logger.info("本地词库文件不存在，将创建新词库")
        return {}

    def _save(self):
        """保存词库到 JSON 文件"""
        os.makedirs(os.path.dirname(self.kb_path), exist_ok=True)
        with open(self.kb_path, 'w', encoding='utf-8') as f:
            json.dump(self.kb, f, ensure_ascii=False, indent=2)

    def add_entry(self, question, answer, keywords=None, category='general'):
        """新增问答对"""
        if not keywords:
            keywords = list(jieba.lcut(question))

        if question not in self.kb:
            self.kb[question] = {
                'answer': answer,
                'keywords': keywords,
                'category': category,
                'hit_count': 0,
            }
            self._save()
            logger.info(f"新增本地词条: {question[:20]}...")

    def match(self, user_question):
        """
        三级匹配策略
        =============
        1. 精确匹配：完全相同的问题
        2. 关键词匹配：计算用户问题关键词与词库关键词的重叠度
        3. 未命中：返回 None
        """
        # 1. 精确匹配
        if user_question in self.kb:
            self.kb[user_question]['hit_count'] += 1
            self._save()
            return self.kb[user_question]['answer']

        # 2. 关键词匹配
        user_words = set(jieba.lcut(user_question))

        best_match = None
        best_score = 0

        for q, entry in self.kb.items():
            kw_set = set(entry.get('keywords', []))
            overlap = len(user_words & kw_set)

            # 权重：重叠越多越好，总关键词越少匹配价值越高
            if overlap > 0:
                score = overlap / max(len(kw_set), 1)
                if score > best_score:
                    best_score = score
                    best_match = entry

        # 阈值判断
        if best_score >= LOCAL_KB_MIN_MATCH * 0.3:
            best_match['hit_count'] += 1
            self._save()
            return best_match['answer']

        return None  # 未命中

    def get_hot_questions(self, top_n=5, min_hits=0):
        """获取热点问题（按命中次数降序）"""
        sorted_q = sorted(
            [(q, e) for q, e in self.kb.items() if e.get('hit_count', 0) >= min_hits],
            key=lambda x: x[1]['hit_count'],
            reverse=True,
        )
        return sorted_q[:top_n]

    def get_answer(self, question):
        """直接获取某问题的答案"""
        entry = self.kb.get(question)
        return entry['answer'] if entry else None

    def export_for_frontend(self):
        """导出用于前端展示的 FAQ 列表"""
        return [
            {
                'question': q,
                'answer': e['answer'][:100] + '...' if len(e['answer']) > 100 else e['answer'],
                'hits': e.get('hit_count', 0),
            }
            for q, e in self.get_hot_questions(top_n=10)
        ]
