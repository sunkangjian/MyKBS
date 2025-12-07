"""
Rerank 模块

提供文档重排序功能，支持多种 Rerank 模型：
- 本地模型（通过 sentence-transformers）
- API 模型（通过 OpenAI 兼容接口）
"""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

import aiohttp


def is_local_model_path(model_name: str) -> bool:
    """检查是否为本地模型路径"""
    path = Path(model_name)
    if path.exists() and path.is_dir():
        has_config = (path / "config.json").exists()
        has_model = any(path.glob("*.safetensors")) or any(path.glob("*.bin"))
        return has_config or has_model
    return False


def get_model_source(model_name: str) -> str:
    """获取模型来源描述"""
    if is_local_model_path(model_name):
        return "本地"
    return "HuggingFace"


@dataclass
class RerankResult:
    """重排序结果"""
    index: int
    score: float
    document: Any


class Reranker:
    """
    文档重排序器

    支持两种模式：
    1. API 模式：调用远程 Rerank API（如 Jina、Cohere 或本地部署的模型）
    2. 本地模式：使用 sentence-transformers 的 CrossEncoder
    """

    def __init__(
        self,
        model_name: str = "Qwen/Qwen3-Reranker-0.6B",
        api_url: Optional[str] = None,
        api_key: Optional[str] = None,
        use_api: bool = False,
        top_n: int = 5,
        score_threshold: float = 0.0
    ):
        """
        初始化 Reranker

        Args:
            model_name: 模型名称
            api_url: API 地址（API 模式）
            api_key: API 密钥（API 模式）
            use_api: 是否使用 API 模式
            top_n: 返回的最大文档数
            score_threshold: 分数阈值，低于此分数的文档将被过滤
        """
        self.model_name = model_name
        self.api_url = api_url
        self.api_key = api_key
        self.use_api = use_api
        self.top_n = top_n
        self.score_threshold = score_threshold

        self._local_model = None
        self._initialized = False

    def _init_local_model(self):
        """懒加载本地模型"""
        if self._local_model is None and not self.use_api:
            try:
                from sentence_transformers import CrossEncoder
                source = get_model_source(self.model_name)
                print(f"[Reranker] 加载模型: {self.model_name} ({source})")
                self._local_model = CrossEncoder(self.model_name)

                # 修复 padding token 问题（需要设置底层模型的 config）
                tokenizer = self._local_model.tokenizer
                if tokenizer.pad_token is None:
                    tokenizer.pad_token = tokenizer.eos_token

                # 关键：设置模型 config 的 pad_token_id
                if self._local_model.model.config.pad_token_id is None:
                    self._local_model.model.config.pad_token_id = tokenizer.pad_token_id
                    print(f"[Reranker] 已设置 pad_token_id: {tokenizer.pad_token_id}")

                self._initialized = True
                print(f"[Reranker] 模型加载完成")
            except ImportError:
                print("[Reranker] 警告: sentence-transformers 未安装，将尝试使用 API 模式")
                self.use_api = True
            except Exception as e:
                print(f"[Reranker] 模型加载失败: {e}")
                raise

    async def rerank(
        self,
        query: str,
        documents: List[Any],
        top_n: Optional[int] = None,
        return_documents: bool = True
    ) -> List[RerankResult]:
        """
        对文档进行重排序

        Args:
            query: 查询文本
            documents: 文档列表（可以是字符串或带 page_content 属性的对象）
            top_n: 返回的最大文档数（覆盖初始化时的设置）
            return_documents: 是否在结果中包含原文档

        Returns:
            重排序后的结果列表
        """
        if not documents:
            return []

        top_n = top_n or self.top_n

        # 提取文档文本
        doc_texts = []
        for doc in documents:
            if hasattr(doc, 'page_content'):
                doc_texts.append(doc.page_content)
            elif isinstance(doc, str):
                doc_texts.append(doc)
            elif isinstance(doc, dict) and 'content' in doc:
                doc_texts.append(doc['content'])
            else:
                doc_texts.append(str(doc))

        if self.use_api:
            scores = await self._rerank_api(query, doc_texts)
        else:
            scores = await self._rerank_local(query, doc_texts)

        # 构建结果
        results = []
        for idx, score in enumerate(scores):
            if score >= self.score_threshold:
                results.append(RerankResult(
                    index=idx,
                    score=score,
                    document=documents[idx] if return_documents else None
                ))

        # 按分数降序排序
        results.sort(key=lambda x: x.score, reverse=True)

        # 返回 top_n 个结果
        return results[:top_n]

    async def _rerank_local(self, query: str, documents: List[str]) -> List[float]:
        """使用本地模型进行重排序"""
        self._init_local_model()

        if self._local_model is None:
            raise RuntimeError("本地模型未能加载")

        # CrossEncoder 需要 (query, doc) 对
        pairs = [(query, doc) for doc in documents]

        # 预测分数
        scores = self._local_model.predict(pairs)

        return scores.tolist()

    async def _rerank_api(self, query: str, documents: List[str]) -> List[float]:
        """使用 API 进行重排序"""
        if not self.api_url:
            raise ValueError("API 模式需要提供 api_url")

        headers = {
            "Content-Type": "application/json"
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        # 构建请求体（兼容 Jina/Cohere 格式）
        payload = {
            "model": self.model_name,
            "query": query,
            "documents": documents,
            "top_n": len(documents)  # 获取所有分数，后续再过滤
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.api_url,
                    json=payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        return self._parse_api_response(result, len(documents))
                    else:
                        error_text = await response.text()
                        print(f"[Reranker] API 请求失败: {response.status} - {error_text}")
                        # 返回默认分数
                        return [0.5] * len(documents)
        except Exception as e:
            print(f"[Reranker] API 请求异常: {e}")
            # 返回默认分数
            return [0.5] * len(documents)

    def _parse_api_response(self, response: Dict[str, Any], doc_count: int) -> List[float]:
        """解析 API 响应"""
        scores = [0.0] * doc_count

        # 尝试不同的响应格式
        results = response.get('results') or response.get('data') or []

        for item in results:
            idx = item.get('index', 0)
            score = item.get('relevance_score') or item.get('score', 0.0)
            if 0 <= idx < doc_count:
                scores[idx] = float(score)

        return scores

    def rerank_sync(
        self,
        query: str,
        documents: List[Any],
        top_n: Optional[int] = None
    ) -> List[RerankResult]:
        """
        同步版本的重排序（仅支持本地模型）

        Args:
            query: 查询文本
            documents: 文档列表
            top_n: 返回的最大文档数

        Returns:
            重排序后的结果列表
        """
        if self.use_api:
            raise RuntimeError("同步模式不支持 API 调用，请使用 rerank() 异步方法")

        if not documents:
            return []

        top_n = top_n or self.top_n

        # 提取文档文本
        doc_texts = []
        for doc in documents:
            if hasattr(doc, 'page_content'):
                doc_texts.append(doc.page_content)
            elif isinstance(doc, str):
                doc_texts.append(doc)
            elif isinstance(doc, dict) and 'content' in doc:
                doc_texts.append(doc['content'])
            else:
                doc_texts.append(str(doc))

        self._init_local_model()

        if self._local_model is None:
            raise RuntimeError("本地模型未能加载")

        # CrossEncoder 需要 (query, doc) 对
        pairs = [(query, doc) for doc in doc_texts]
        scores = self._local_model.predict(pairs)

        # 构建结果
        results = []
        for idx, score in enumerate(scores):
            if score >= self.score_threshold:
                results.append(RerankResult(
                    index=idx,
                    score=float(score),
                    document=documents[idx]
                ))

        # 按分数降序排序
        results.sort(key=lambda x: x.score, reverse=True)

        return results[:top_n]


# 全局 Reranker 实例（懒加载）
_reranker_instance: Optional[Reranker] = None


def get_reranker(
    model_name: str = "Qwen/Qwen3-Reranker-0.6B",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    use_api: bool = False,
    top_n: int = 5,
    score_threshold: float = 0.0
) -> Reranker:
    """
    获取 Reranker 实例（单例模式）

    Args:
        model_name: 模型名称
        api_url: API 地址
        api_key: API 密钥
        use_api: 是否使用 API 模式
        top_n: 返回的最大文档数
        score_threshold: 分数阈值

    Returns:
        Reranker 实例
    """
    global _reranker_instance

    if _reranker_instance is None:
        _reranker_instance = Reranker(
            model_name=model_name,
            api_url=api_url,
            api_key=api_key,
            use_api=use_api,
            top_n=top_n,
            score_threshold=score_threshold
        )

    return _reranker_instance
