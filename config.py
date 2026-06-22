"""
全局配置文件
============
所有环境变量从 .env 文件读取，敏感信息不上传到 GitHub。
"""
import os
from pathlib import Path

# -------------------- 路径配置 --------------------
ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
LOGS_DIR = ROOT_DIR / "logs"

DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# -------------------- 数据库配置 --------------------
DB_PATH = str(DATA_DIR / "campus_resources.db")
CHROMA_DB_PATH = str(DATA_DIR / "chroma_db")
LOCAL_KB_PATH = str(ROOT_DIR / "ai_models" / "local_knowledge_base.json")

# -------------------- API 配置（从环境变量读取）--------------------
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"

# API 调用限制
DAILY_API_LIMIT = 100          # 每日最大 API 调用次数
MAX_TOKENS = 500               # 单次最大 token 数
TEMPERATURE = 0.3              # 低温度降低幻觉

# -------------------- 爬虫配置 --------------------
CRAWL_INTERVAL = 6             # 每次请求间隔（秒）
DAILY_CRAWL_LIMIT = 10         # 每日同一域名最大爬取次数

# 爬取目标（示例 URL，部署时修改为实际目标）
TARGETS = {
    "library_seat": {
        "url": "",             # 图书馆座位系统公开页面 URL
        "enabled": False,      # 部署时设为 True
    },
    "classroom": {
        "url": "",             # 空闲教室查询页面 URL
        "enabled": False,
    },
}

# User-Agent 轮换池
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
]

# -------------------- Prophet 配置 --------------------
PROPHET_CONFIG = {
    "weekly_seasonality": True,
    "daily_seasonality": True,
    "seasonality_mode": "multiplicative",
    "changepoint_prior_scale": 0.05,
    "seasonality_prior_scale": 10.0,
}

# -------------------- 嵌入模型配置 --------------------
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
RAG_TOP_K = 3

# -------------------- 本地词库配置 --------------------
LOCAL_KB_MIN_MATCH = 2         # 关键词匹配最少命中数
