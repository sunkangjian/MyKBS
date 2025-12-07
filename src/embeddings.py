"""
Embedding 模块

提供统一的文本向量化功能，支持多种 Embedding 模型：
- HuggingFace 本地模型
- OpenAI 兼容 API
"""

import os
from typing import List, Optional, Literal
from enum import Enum
from pathlib import Path

from langchain_core.embeddings import Embeddings


class EmbeddingProvider(str, Enum):
    """Embedding 提供者类型"""
    HUGGINGFACE = "huggingface"
    OPENAI = "openai"


def is_local_model_path(model_name: str) -> bool:
    """检查是否为本地模型路径"""
    path = Path(model_name)
    # 检查是否为绝对路径或相对路径，且目录存在
    if path.exists() and path.is_dir():
        # 检查是否包含模型文件
        has_config = (path / "config.json").exists()
        has_model = any(path.glob("*.safetensors")) or any(path.glob("*.bin"))
        return has_config or has_model
    return False


def get_model_source(model_name: str) -> str:
    """获取模型来源描述"""
    if is_local_model_path(model_name):
        return "本地"
    return "HuggingFace"


class EmbeddingManager:
    """
    Embedding 管理器

    统一管理 Embedding 模型的创建和配置
    """

    def __init__(
        self,
        provider: str = "huggingface",
        model_name: str = "Qwen/Qwen3-Embedding-0.6B",
        api_url: Optional[str] = None,
        api_key: Optional[str] = None,
        device: str = "cpu",
        normalize_embeddings: bool = True
    ):
        """
        初始化 Embedding 管理器

        Args:
            provider: 提供者类型 ("huggingface" 或 "openai")
            model_name: 模型名称
            api_url: API 地址（OpenAI 模式）
            api_key: API 密钥（OpenAI 模式）
            device: 计算设备 ("cpu", "cuda", "mps")
            normalize_embeddings: 是否归一化向量
        """
        self.provider = provider.lower()
        self.model_name = model_name
        self.api_url = api_url
        self.api_key = api_key
        self.device = device
        self.normalize_embeddings = normalize_embeddings

        self._embeddings: Optional[Embeddings] = None

    def get_embeddings(self) -> Embeddings:
        """
        获取 Embeddings 实例（懒加载）

        Returns:
            Embeddings 实例
        """
        if self._embeddings is None:
            self._embeddings = self._create_embeddings()
        return self._embeddings

    def _create_embeddings(self) -> Embeddings:
        """创建 Embeddings 实例"""
        if self.provider == EmbeddingProvider.HUGGINGFACE:
            return self._create_huggingface_embeddings()
        elif self.provider == EmbeddingProvider.OPENAI:
            return self._create_openai_embeddings()
        else:
            raise ValueError(f"不支持的 Embedding 提供者: {self.provider}")

    def _create_huggingface_embeddings(self) -> Embeddings:
        """创建 HuggingFace Embeddings"""
        from langchain_huggingface import HuggingFaceEmbeddings

        source = get_model_source(self.model_name)
        print(f"[Embedding] 加载模型: {self.model_name} ({source}), device={self.device}")

        return HuggingFaceEmbeddings(
            model_name=self.model_name,
            model_kwargs={'device': self.device},
            encode_kwargs={'normalize_embeddings': self.normalize_embeddings}
        )

    def _create_openai_embeddings(self) -> Embeddings:
        """创建 OpenAI 兼容 Embeddings"""
        from langchain_openai import OpenAIEmbeddings

        print(f"[Embedding] 使用 OpenAI API: {self.model_name}, api_url={self.api_url}")

        return OpenAIEmbeddings(
            model=self.model_name,
            openai_api_key=self.api_key or "not-needed",
            openai_api_base=self.api_url
        )

    def embed_query(self, text: str) -> List[float]:
        """
        对查询文本进行向量化

        Args:
            text: 查询文本

        Returns:
            向量列表
        """
        return self.get_embeddings().embed_query(text)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        对多个文本进行向量化

        Args:
            texts: 文本列表

        Returns:
            向量列表的列表
        """
        return self.get_embeddings().embed_documents(texts)


# 全局 Embedding 实例（懒加载）
_embedding_manager: Optional[EmbeddingManager] = None


def get_embedding_manager(
    provider: str = "huggingface",
    model_name: str = "Qwen/Qwen3-Embedding-0.6B",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    device: str = "cpu",
    normalize_embeddings: bool = True
) -> EmbeddingManager:
    """
    获取全局 Embedding 管理器（单例模式）

    Args:
        provider: 提供者类型
        model_name: 模型名称
        api_url: API 地址
        api_key: API 密钥
        device: 计算设备
        normalize_embeddings: 是否归一化向量

    Returns:
        EmbeddingManager 实例
    """
    global _embedding_manager

    if _embedding_manager is None:
        _embedding_manager = EmbeddingManager(
            provider=provider,
            model_name=model_name,
            api_url=api_url,
            api_key=api_key,
            device=device,
            normalize_embeddings=normalize_embeddings
        )

    return _embedding_manager


def get_embeddings(
    provider: str = "huggingface",
    model_name: str = "Qwen/Qwen3-Embedding-0.6B",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    device: str = "cpu",
    normalize_embeddings: bool = True
) -> Embeddings:
    """
    获取 Embeddings 实例的便捷函数

    Args:
        provider: 提供者类型
        model_name: 模型名称
        api_url: API 地址
        api_key: API 密钥
        device: 计算设备
        normalize_embeddings: 是否归一化向量

    Returns:
        Embeddings 实例
    """
    manager = get_embedding_manager(
        provider=provider,
        model_name=model_name,
        api_url=api_url,
        api_key=api_key,
        device=device,
        normalize_embeddings=normalize_embeddings
    )
    return manager.get_embeddings()
