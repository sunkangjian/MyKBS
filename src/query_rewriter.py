"""
Query 改写模块

提供智能查询改写功能，优化检索效果：
- 结合对话历史进行指代消解
- 补充上下文信息
- 生成多个检索查询（可选）
"""

import re
from typing import List, Optional
from dataclasses import dataclass


@dataclass
class RewriteResult:
    """改写结果"""
    original_query: str
    rewritten_query: str
    sub_queries: List[str]  # 可选的子查询列表
    skipped: bool = False  # 是否跳过改写


class QueryRewriter:
    """
    查询改写器

    使用 LLM 对用户查询进行改写，解决以下问题：
    1. 指代消解：将"它"、"这个"等指代词替换为具体内容
    2. 上下文补充：根据对话历史补充查询信息
    3. 查询扩展：生成多个相关查询提高召回率
    """

    # 不需要改写的简单对话模式
    SKIP_PATTERNS = [
        # 简短回复
        r'^(好的?|行|嗯|哦|是的?|对|ok|OK|好吧|明白|知道了?|了解|谢谢|感谢|拜拜|再见|88)$',
        # 打招呼
        r'^(你好|hello|hi|嗨|早|早上好|下午好|晚上好|晚安)$',
        # 确认/否定
        r'^(是|否|对|不对|不是|没有|有|可以|不行|不可以)$',
        # 语气词
        r'^[啊呀哦嗯哈呵嘿噢唉]+$',
    ]

    def __init__(
        self,
        llm=None,
        enable_sub_queries: bool = False,
        max_sub_queries: int = 3
    ):
        """
        初始化 Query 改写器

        Args:
            llm: LLM 实例，如果为 None 则懒加载
            enable_sub_queries: 是否生成子查询
            max_sub_queries: 最大子查询数量
        """
        self._llm = llm
        self.enable_sub_queries = enable_sub_queries
        self.max_sub_queries = max_sub_queries

        # 编译跳过模式
        self._skip_patterns = [re.compile(p, re.IGNORECASE) for p in self.SKIP_PATTERNS]

        # 改写提示词
        self.rewrite_prompt = """你是一个查询改写助手。请根据对话历史，将用户的当前查询改写为一个独立、完整、适合检索的查询。

要求：
1. 解决指代问题：将"它"、"这个"、"那个"、"上面"等指代词替换为具体内容
2. 补充必要上下文：确保改写后的查询能够独立理解
3. 保持查询意图：不要改变用户的原始查询意图
4. 简洁明了：改写后的查询应该简洁，便于检索
5. 如果当前查询已经足够清晰完整，直接返回原查询即可
6. 不要添加任何解释、前缀或对话格式

对话历史：
{history}

当前查询：{query}

改写后的查询："""

        # 子查询生成提示词
        self.sub_query_prompt = """基于用户的查询，生成{max_queries}个相关的检索查询，用于提高检索的召回率。

要求：
1. 每个查询从不同角度描述用户的信息需求
2. 包含原始查询的核心概念
3. 可以包含同义词或相关概念
4. 每行一个查询

用户查询：{query}

请生成{max_queries}个相关查询（每行一个）："""

    def _get_llm(self):
        """懒加载 LLM"""
        if self._llm is None:
            from langchain_deepseek import ChatDeepSeek
            from .config import settings

            self._llm = ChatDeepSeek(
                model=settings.model_name,
                api_key=settings.openai_api_key or "ollama",
                api_base=settings.openai_base_url,
                temperature=0.1,  # 使用较低温度保证稳定性
                streaming=False,
            )
        return self._llm

    def _should_skip_rewrite(self, query: str) -> bool:
        """
        检查是否应该跳过改写

        Args:
            query: 用户查询

        Returns:
            是否跳过
        """
        query = query.strip()

        # 查询太短（少于3个字符）
        if len(query) < 3:
            return True

        # 匹配跳过模式
        for pattern in self._skip_patterns:
            if pattern.match(query):
                return True

        return False

    def _clean_rewritten_query(self, rewritten: str, original: str) -> str:
        """
        清理改写后的查询

        Args:
            rewritten: 改写后的原始输出
            original: 原始查询

        Returns:
            清理后的查询
        """
        # 移除常见的对话格式标记
        patterns_to_remove = [
            r'^<[^>]+>',  # <xxx> 标记
            r'^[\[\(][^\]\)]+[\]\)]',  # [xxx] 或 (xxx) 标记
            r'^(Human|User|Assistant|AI|Q|A|问|答)[:\uff1a]\s*',  # 对话角色前缀
            r'^(改写后的?查询|改写后|查询|Query|Rewritten)[:\uff1a]\s*',  # 改写前缀
            r'^\d+[\.、\)）]\s*',  # 数字编号
            r'^[-\*]\s*',  # 列表标记
        ]

        result = rewritten.strip()

        # 多次清理直到稳定
        for _ in range(3):
            old_result = result
            for pattern in patterns_to_remove:
                result = re.sub(pattern, '', result, flags=re.IGNORECASE).strip()
            if result == old_result:
                break

        # 移除首尾引号
        if (result.startswith('"') and result.endswith('"')) or \
           (result.startswith("'") and result.endswith("'")):
            result = result[1:-1].strip()

        # 如果结果包含换行，只取第一行
        if '\n' in result:
            result = result.split('\n')[0].strip()

        # 如果结果为空、太短或明显异常，返回原查询
        if len(result) < 2 or len(result) > len(original) * 5:
            return original

        # 检查是否包含异常字符（可能是模型输出格式错误）
        if '<' in result and '>' in result:
            # 可能包含残留的标记
            result = re.sub(r'<[^>]*>', '', result).strip()
            if len(result) < 2:
                return original

        return result

    async def rewrite(
        self,
        query: str,
        history: Optional[str] = None,
        generate_sub_queries: Optional[bool] = None
    ) -> RewriteResult:
        """
        改写查询

        Args:
            query: 原始查询
            history: 对话历史（格式：用户: xxx\n助手: xxx）
            generate_sub_queries: 是否生成子查询，None 则使用默认配置

        Returns:
            改写结果，包含改写后的查询和可选的子查询
        """
        rewritten_query = query
        sub_queries = []
        skipped = False

        # 检查是否需要跳过改写
        if self._should_skip_rewrite(query):
            print(f"[QueryRewriter] 跳过改写（简单对话）: {query}")
            return RewriteResult(
                original_query=query,
                rewritten_query=query,
                sub_queries=[],
                skipped=True
            )

        # 如果有对话历史，进行改写
        if history and history.strip():
            rewritten_query = await self._rewrite_with_history(query, history)

        # 生成子查询
        should_generate = generate_sub_queries if generate_sub_queries is not None else self.enable_sub_queries
        if should_generate:
            sub_queries = await self._generate_sub_queries(rewritten_query)

        return RewriteResult(
            original_query=query,
            rewritten_query=rewritten_query,
            sub_queries=sub_queries,
            skipped=skipped
        )

    async def _rewrite_with_history(self, query: str, history: str) -> str:
        """根据对话历史改写查询"""
        try:
            llm = self._get_llm()

            prompt = self.rewrite_prompt.format(
                history=history,
                query=query
            )

            response = await llm.ainvoke(prompt)
            rewritten = response.content.strip()

            # 清理改写结果
            rewritten = self._clean_rewritten_query(rewritten, query)

            print(f"[QueryRewriter] 原始: {query}")
            print(f"[QueryRewriter] 改写: {rewritten}")

            return rewritten

        except Exception as e:
            print(f"[QueryRewriter] 改写失败: {e}")
            return query

    async def _generate_sub_queries(self, query: str) -> List[str]:
        """生成子查询"""
        try:
            llm = self._get_llm()

            prompt = self.sub_query_prompt.format(
                query=query,
                max_queries=self.max_sub_queries
            )

            response = await llm.ainvoke(prompt)
            content = response.content.strip()

            # 解析多行输出
            lines = [line.strip() for line in content.split('\n') if line.strip()]

            # 清理编号前缀
            sub_queries = []
            for line in lines[:self.max_sub_queries]:
                # 移除 "1." "1、" "1)" "-" 等前缀
                cleaned = line.lstrip('0123456789.-、)）').strip()
                if cleaned and cleaned != query:
                    sub_queries.append(cleaned)

            return sub_queries

        except Exception as e:
            print(f"[QueryRewriter] 生成子查询失败: {e}")
            return []

    def rewrite_sync(self, query: str, history: Optional[str] = None) -> str:
        """
        同步版本的查询改写（简化版，仅改写）

        Args:
            query: 原始查询
            history: 对话历史

        Returns:
            改写后的查询
        """
        import asyncio

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        result = loop.run_until_complete(self.rewrite(query, history, False))
        return result.rewritten_query


# 全局实例
_query_rewriter: Optional[QueryRewriter] = None


def get_query_rewriter(
    enable_sub_queries: bool = False,
    max_sub_queries: int = 3
) -> QueryRewriter:
    """获取 QueryRewriter 实例（单例）"""
    global _query_rewriter

    if _query_rewriter is None:
        _query_rewriter = QueryRewriter(
            enable_sub_queries=enable_sub_queries,
            max_sub_queries=max_sub_queries
        )

    return _query_rewriter
