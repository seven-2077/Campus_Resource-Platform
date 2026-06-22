"""
RAG 检索增强智能问答引擎（第二级 + 第三级）
============================================
集成向量检索 + DeepSeek API 调用 + 本地词库三级漏斗。
"""
import logging
import os
from datetime import date

import requests
import jieba
import numpy as np

from config import (
    DEEPSEEK_API_KEY, DEEPSEEK_API_URL, DEEPSEEK_MODEL,
    DAILY_API_LIMIT, MAX_TOKENS, TEMPERATURE,
    RAG_TOP_K, EMBEDDING_MODEL_NAME,
)
from .local_kb import LocalKnowledgeBase
from .prompt_templates import (
    SYSTEM_PROMPT, get_qa_prompt, get_forecast_prompt, get_answer_without_data
)

logger = logging.getLogger(__name__)


class RAGEngine:
    """
    RAG 引擎——三级问答漏斗
    =======================

    第一级：本地词库关键词匹配（零成本）
    第二级：向量库检索 + 规则回答（零成本）
    第三级：DeepSeek API 调用（有成本）
    """

    def __init__(self, collection=None, embedder=None):
        self.local_kb = LocalKnowledgeBase()

        # 向量检索组件（延迟初始化，首次使用时加载）
        self.collection = collection
        self.embedder = embedder

        # API 调用计数器（单日）
        self._api_today_count = 0
        self._api_date = date.today()

    def _ensure_vector_db(self):
        """
        确保向量数据库和嵌入模型已加载
        延迟加载以加快启动速度
        """
        if self.collection is not None and self.embedder is not None:
            return True

        try:
            import chromadb
            from sentence_transformers import SentenceTransformer

            if self.embedder is None:
                logger.info(f"加载嵌入模型: {EMBEDDING_MODEL_NAME}")
                self.embedder = SentenceTransformer(EMBEDDING_MODEL_NAME)

            if self.collection is None:
                from config import CHROMA_DB_PATH
                client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
                self.collection = client.get_or_create_collection(
                    name="campus_resources",
                    metadata={"hnsw:space": "cosine"}
                )
            return True

        except ImportError as e:
            logger.warning(f"向量数据库组件未安装: {e}")
            return False
        except Exception as e:
            logger.error(f"向量数据库初始化失败: {e}")
            return False

    def _check_api_limit(self):
        """检查当日 API 调用是否超限"""
        today = date.today()
        if today != self._api_date:
            self._api_today_count = 0
            self._api_date = today

        if self._api_today_count >= DAILY_API_LIMIT:
            logger.warning(f"当日 API 调用已超限（{DAILY_API_LIMIT}次）")
            return False
        return True

    def _call_deepseek_api(self, prompt):
        """
        调用 DeepSeek API
        ==================
        返回: (回答文本, 本次消耗的 token 数)
        """
        if not self._check_api_limit():
            return "今日 API 调用次数已达上限，请明天再试。你也可以查看「常见问题」区域获取已有答案。", 0

        try:
            response = requests.post(
                DEEPSEEK_API_URL,
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": DEEPSEEK_MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": TEMPERATURE,
                    "max_tokens": MAX_TOKENS,
                    "top_p": 0.9,
                },
                timeout=30,
            )
            response.raise_for_status()
            result = response.json()

            self._api_today_count += 1

            answer = result['choices'][0]['message']['content']
            tokens = result.get('usage', {}).get('total_tokens', 0)
            logger.info(f"DeepSeek API 调用成功, 消耗 {tokens} tokens")

            return answer, tokens

        except requests.RequestException as e:
            logger.error(f"DeepSeek API 调用失败: {e}")
            return "抱歉，AI 回答服务暂时不可用。你可以查看「常见问题」或「资源总览」获取已有数据。", 0

    def answer(self, question, use_api=True):
        """
        三级问答漏斗——核心方法

        参数
        ----
        question : str
            用户问题
        use_api : bool
            是否允许调用 DeepSeek API（离线模式设为 False）

        返回
        ----
        dict: {
            'answer': str,
            'source': str（'local_kb' / 'rag' / 'deepseek_api' / 'fallback'）,
            'cost': float,
        }
        """
        # ===== 第一级：本地词库 =====
        local_answer = self.local_kb.match(question)
        if local_answer:
            logger.info(f"[三级漏斗-第一级] 本地词库命中: {question[:20]}...")
            return {
                'answer': local_answer,
                'source': 'local_kb',
                'cost': 0,
            }

        # ===== 第二级：RAG 向量检索 =====
        if self._ensure_vector_db():
            try:
                # 向量化问题
                query_embedding = self.embedder.encode([question]).tolist()

                # 检索
                results = self.collection.query(
                    query_embeddings=query_embedding,
                    n_results=RAG_TOP_K,
                )

                if results['documents'] and results['documents'][0]:
                    context = "\n".join(results['documents'][0])

                    # 第二级返回：直接返回检索到的内容（不调 API）
                    logger.info(f"[三级漏斗-第二级] RAG 检索命中，返回检索内容")
                    return {
                        'answer': f"根据当前数据：\n{context}",
                        'source': 'rag',
                        'cost': 0,
                    }

            except Exception as e:
                logger.warning(f"RAG 检索失败: {e}")

        # ===== 第三级：DeepSeek API =====
        if use_api:
            answer, tokens = self._call_deepseek_api(
                get_qa_prompt("暂无相关数据。", question)
            )

            # 将本次问答回写到本地词库
            keywords = list(jieba.lcut(question))
            self.local_kb.add_entry(question, answer, keywords)

            logger.info(f"[三级漏斗-第三级] API 调用并回写到本地词库")
            return {
                'answer': answer,
                'source': 'deepseek_api',
                'cost': tokens * 0.001,  # 粗略估算
            }

        # ===== 兜底：无数据时不编造 =====
        return {
            'answer': get_answer_without_data(question),
            'source': 'fallback',
            'cost': 0,
        }

    def add_documents(self, docs, doc_ids):
        """
        将文档加入向量知识库

        参数
        ----
        docs : list[str]
            文档文本列表
        doc_ids : list[str]
            文档 ID 列表
        """
        if not self._ensure_vector_db():
            logger.error("向量数据库未就绪，无法添加文档")
            return

        embeddings = self.embedder.encode(docs, show_progress_bar=False).tolist()
        self.collection.add(
            documents=docs,
            embeddings=embeddings,
            ids=doc_ids,
        )
        logger.info(f"成功添加 {len(docs)} 条文档到向量知识库")
