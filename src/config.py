from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    """应用配置"""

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
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"
    model_temperature: float = 0.1

    # 深度思考配置
    enable_deep_thinking: bool = True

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

    class Config:
        env_file = ".env"
        env_file_encoding = 'utf-8'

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