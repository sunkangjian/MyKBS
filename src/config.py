from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
import os


class Settings(BaseSettings):
    """应用配置"""

    # 使用 model_config 替代 class Config (pydantic-settings v2)
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # 应用基础配置
    app_name: str = "智能企业知识问答系统"
    app_version: str = "1.0.0"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000

    # 大模型配置
    openai_api_key: str = ""
    openai_base_url: str = "http://localhost:11434/v1"
    model_name: str = "deepseek-r1:8b"
    model_temperature: float = 0.1

    # Embedding 配置
    embedding_provider: str = "huggingface"  # "huggingface" 或 "openai"
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"
    embedding_api_url: str = ""  # OpenAI 模式时的 API 地址
    embedding_api_key: str = ""  # OpenAI 模式时的 API 密钥
    embedding_device: str = "cpu"  # "cpu", "cuda", "mps"
    embedding_normalize: bool = True  # 是否归一化向量

    # 深度思考配置
    enable_deep_thinking: bool = True

    # Rerank 配置
    rerank_enabled: bool = True
    rerank_model: str = "Qwen/Qwen3-Reranker-0.6B"
    rerank_api_url: str = ""  # 留空则使用本地模型
    rerank_api_key: str = ""
    rerank_top_n: int = 5  # Rerank 后返回的文档数
    rerank_initial_k: int = 20  # 初始检索的文档数（Rerank 前）

    # Query 改写配置
    query_rewrite_enabled: bool = True  # 是否启用查询改写
    query_rewrite_sub_queries: bool = False  # 是否生成子查询
    query_rewrite_max_sub_queries: int = 3  # 最大子查询数量

    # 智能路由配置
    smart_routing_enabled: bool = True  # 是否启用智能路由
    smart_routing_auto: bool = True  # 是否启用自动路由（LLM判断）
    smart_routing_default: str = "knowledge_base"  # 默认路由: knowledge_base, web_search, hybrid, direct_answer

    # 向量数据库配置
    chroma_persist_directory: str = "./data/chroma"
    collection_name: str = "knowledge_base"

    # 文档处理配置
    upload_directory: str = "./data/uploads"
    max_file_size_mb: int = 50
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # 安全配置
    secret_key: str = "default-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # 跨域配置
    allowed_origins: List[str] = ["*"]
    allowed_methods: List[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    allowed_headers: List[str] = ["*"]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # 确保必要的目录存在
        self._ensure_directories()

    def _ensure_directories(self):
        """确保必要的目录存在"""
        os.makedirs(self.upload_directory, exist_ok=True)
        os.makedirs(self.chroma_persist_directory, exist_ok=True)
        os.makedirs("./data", exist_ok=True)


# 创建全局配置实例
settings = Settings()