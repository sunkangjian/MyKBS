"""
智能查询路由模块

根据查询类型智能选择处理策略：
- knowledge_base: 使用知识库检索
- web_search: 使用联网搜索
- hybrid: 同时使用知识库和联网搜索
- direct_answer: 直接回答（闲聊、简单问题）
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

from langchain_deepseek import ChatDeepSeek
from langchain_core.messages import HumanMessage


class RouteType(Enum):
    """路由类型"""
    KNOWLEDGE_BASE = "knowledge_base"  # 知识库检索
    WEB_SEARCH = "web_search"          # 联网搜索
    HYBRID = "hybrid"                   # 混合模式
    DIRECT_ANSWER = "direct_answer"     # 直接回答


@dataclass
class RouteDecision:
    """路由决策结果"""
    route_type: RouteType
    confidence: float
    reason: str
    use_knowledge_base: bool
    use_web_search: bool
    suggested_search_query: Optional[str] = None


class QueryRouter:
    """
    智能查询路由器

    使用 LLM 分析查询意图，决定最佳处理策略
    """

    # 路由分类提示词
    ROUTER_PROMPT = """你是一个智能查询分类器。请分析用户的问题，判断应该使用哪种方式来回答。

分类规则：
1. **knowledge_base（知识库）**: 需要查询特定领域知识、公司内部文档、技术文档、产品信息等
   - 例如："我们公司的请假流程是什么？"、"项目A的技术架构是怎样的？"

2. **web_search（联网搜索）**: 需要最新信息、实时数据、新闻事件、外部公开信息
   - 例如："今天的天气怎么样？"、"最新的AI技术进展"、"某公司股价"

3. **hybrid（混合模式）**: 需要结合内部知识和外部信息
   - 例如："我们的产品和竞品XX相比有什么优势？"、"如何将最新的XX技术应用到我们项目中？"

4. **direct_answer（直接回答）**: 简单闲聊、打招呼、简单计算、常识问题
   - 例如："你好"、"1+1等于几"、"今天星期几"、"你是谁"

请严格按照以下JSON格式返回结果（不要包含任何其他内容）：
```json
{
    "route_type": "knowledge_base|web_search|hybrid|direct_answer",
    "confidence": 0.0-1.0,
    "reason": "分类原因简述",
    "suggested_search_query": "优化后的搜索查询（如果需要）"
}
```

用户问题：{query}

对话历史（如果有）：
{history}
"""

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        temperature: float = 0.1,
        enable_auto_routing: bool = True
    ):
        """
        初始化路由器

        Args:
            model_name: LLM 模型名称
            api_key: API 密钥
            api_base: API 地址
            temperature: 生成温度
            enable_auto_routing: 是否启用自动路由
        """
        self.model_name = model_name
        self.api_key = api_key
        self.api_base = api_base
        self.temperature = temperature
        self.enable_auto_routing = enable_auto_routing

        self._llm = None

    def _get_llm(self) -> ChatDeepSeek:
        """获取 LLM 实例（懒加载）"""
        if self._llm is None:
            from .config import settings
            self._llm = ChatDeepSeek(
                model=self.model_name or settings.model_name,
                api_key=self.api_key or settings.openai_api_key or "ollama",
                api_base=self.api_base or settings.openai_base_url,
                temperature=self.temperature
            )
        return self._llm

    async def route(
        self,
        query: str,
        history: Optional[str] = None,
        force_route: Optional[RouteType] = None
    ) -> RouteDecision:
        """
        路由查询

        Args:
            query: 用户查询
            history: 对话历史
            force_route: 强制使用的路由类型（跳过自动判断）

        Returns:
            路由决策结果
        """
        # 如果禁用自动路由，默认使用知识库
        if not self.enable_auto_routing:
            return RouteDecision(
                route_type=RouteType.KNOWLEDGE_BASE,
                confidence=1.0,
                reason="自动路由已禁用，使用默认知识库模式",
                use_knowledge_base=True,
                use_web_search=False
            )

        # 如果强制指定路由
        if force_route:
            return self._create_forced_decision(force_route)

        # 使用规则快速判断
        quick_decision = self._quick_route(query)
        if quick_decision and quick_decision.confidence >= 0.9:
            print(f"[Router] 快速路由: {quick_decision.route_type.value} (confidence={quick_decision.confidence})")
            return quick_decision

        # 使用 LLM 进行智能路由
        try:
            decision = await self._llm_route(query, history)
            print(f"[Router] LLM路由: {decision.route_type.value} (confidence={decision.confidence})")
            return decision
        except Exception as e:
            print(f"[Router] LLM路由失败: {e}，使用快速路由结果")
            # 如果 LLM 路由失败，使用快速判断结果或默认知识库
            return quick_decision or RouteDecision(
                route_type=RouteType.KNOWLEDGE_BASE,
                confidence=0.5,
                reason="路由失败，使用默认知识库模式",
                use_knowledge_base=True,
                use_web_search=False
            )

    def _quick_route(self, query: str) -> Optional[RouteDecision]:
        """
        基于规则的快速路由

        Args:
            query: 用户查询

        Returns:
            路由决策，如果无法确定则返回 None
        """
        query_lower = query.lower().strip()

        # 直接回答模式的关键词
        direct_patterns = [
            # 打招呼
            "你好", "hello", "hi", "嗨", "早上好", "下午好", "晚上好",
            # 自我介绍
            "你是谁", "你叫什么", "介绍一下你自己",
            # 简单问题
            "今天星期几", "现在几点", "谢谢", "再见", "拜拜",
        ]

        for pattern in direct_patterns:
            if pattern in query_lower:
                return RouteDecision(
                    route_type=RouteType.DIRECT_ANSWER,
                    confidence=0.95,
                    reason=f"匹配直接回答模式: {pattern}",
                    use_knowledge_base=False,
                    use_web_search=False
                )

        # 联网搜索模式的关键词
        web_patterns = [
            # 实时信息
            "今天", "最新", "最近", "现在", "目前", "当前",
            # 新闻事件
            "新闻", "热点", "热搜", "事件", "进展",
            # 天气
            "天气", "气温", "下雨", "温度",
            # 股票/金融
            "股价", "股票", "汇率", "涨跌",
            # 搜索意图
            "搜索", "查一下", "帮我查", "搜一下",
            # 外部信息
            "官网", "官方", "网上",
        ]

        web_score = sum(1 for p in web_patterns if p in query_lower)
        if web_score >= 2:
            return RouteDecision(
                route_type=RouteType.WEB_SEARCH,
                confidence=0.85,
                reason=f"匹配联网搜索模式，关键词数: {web_score}",
                use_knowledge_base=False,
                use_web_search=True,
                suggested_search_query=query
            )

        # 知识库模式的关键词
        kb_patterns = [
            # 内部信息
            "我们", "公司", "内部", "文档", "资料",
            # 流程制度
            "流程", "制度", "规定", "政策",
            # 产品相关
            "产品", "功能", "使用", "操作",
            # 技术相关
            "代码", "接口", "配置", "部署",
        ]

        kb_score = sum(1 for p in kb_patterns if p in query_lower)
        if kb_score >= 2:
            return RouteDecision(
                route_type=RouteType.KNOWLEDGE_BASE,
                confidence=0.85,
                reason=f"匹配知识库模式，关键词数: {kb_score}",
                use_knowledge_base=True,
                use_web_search=False
            )

        # 混合模式的关键词
        hybrid_patterns = [
            "对比", "比较", "竞品", "行业",
            "结合", "参考", "借鉴",
        ]

        if any(p in query_lower for p in hybrid_patterns):
            return RouteDecision(
                route_type=RouteType.HYBRID,
                confidence=0.8,
                reason="匹配混合模式关键词",
                use_knowledge_base=True,
                use_web_search=True
            )

        # 无法快速判断，返回低置信度的知识库模式
        return RouteDecision(
            route_type=RouteType.KNOWLEDGE_BASE,
            confidence=0.5,
            reason="无法快速判断，默认使用知识库",
            use_knowledge_base=True,
            use_web_search=False
        )

    async def _llm_route(self, query: str, history: Optional[str] = None) -> RouteDecision:
        """
        使用 LLM 进行智能路由

        Args:
            query: 用户查询
            history: 对话历史

        Returns:
            路由决策
        """
        import json

        prompt = self.ROUTER_PROMPT.format(
            query=query,
            history=history or "无"
        )

        llm = self._get_llm()
        response = await llm.ainvoke([HumanMessage(content=prompt)])
        content = response.content.strip()

        # 提取 JSON
        try:
            result = self._extract_json(content)

            if result is None:
                raise ValueError("无法从响应中提取有效的 JSON")

            # 解析路由类型
            route_type_str = result.get('route_type', 'knowledge_base')
            route_type = RouteType(route_type_str)

            # 构建决策
            return RouteDecision(
                route_type=route_type,
                confidence=float(result.get('confidence', 0.8)),
                reason=result.get('reason', ''),
                use_knowledge_base=route_type in [RouteType.KNOWLEDGE_BASE, RouteType.HYBRID],
                use_web_search=route_type in [RouteType.WEB_SEARCH, RouteType.HYBRID],
                suggested_search_query=result.get('suggested_search_query')
            )

        except (json.JSONDecodeError, ValueError, KeyError) as e:
            print(f"[Router] 解析 LLM 响应失败: {e}, content={content[:200]}")
            # 返回默认决策
            return RouteDecision(
                route_type=RouteType.KNOWLEDGE_BASE,
                confidence=0.6,
                reason="LLM响应解析失败，使用默认知识库模式",
                use_knowledge_base=True,
                use_web_search=False
            )

    def _extract_json(self, content: str) -> Optional[dict]:
        """
        从 LLM 响应中提取 JSON

        Args:
            content: LLM 响应内容

        Returns:
            解析后的字典，失败返回 None
        """
        import json
        import re

        content = content.strip()

        # 移除可能的 markdown 代码块标记
        if '```' in content:
            # 提取代码块内容 - 使用非贪婪匹配
            code_block_pattern = r'```(?:json)?[\s\n]*(.*?)[\s\n]*```'
            code_block_match = re.search(code_block_pattern, content, re.DOTALL)
            if code_block_match:
                content = code_block_match.group(1).strip()

        # 尝试找到 JSON 对象的起始和结束位置
        start_idx = content.find('{')
        if start_idx == -1:
            return None

        # 从起始位置开始，找到匹配的结束括号
        depth = 0
        end_idx = start_idx
        for i in range(start_idx, len(content)):
            if content[i] == '{':
                depth += 1
            elif content[i] == '}':
                depth -= 1
                if depth == 0:
                    end_idx = i + 1
                    break

        if depth != 0:
            return None

        json_str = content[start_idx:end_idx]

        # 尝试解析 JSON
        try:
            result = json.loads(json_str)
            if isinstance(result, dict) and 'route_type' in result:
                return result
        except json.JSONDecodeError:
            pass

        # 如果失败，尝试修复常见问题
        # 1. 移除可能的尾随逗号
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)

        # 2. 处理单引号
        # 注意：这个替换可能不完美，但对于简单情况有效
        if "'" in json_str and '"' not in json_str:
            json_str = json_str.replace("'", '"')

        try:
            result = json.loads(json_str)
            if isinstance(result, dict) and 'route_type' in result:
                return result
        except json.JSONDecodeError:
            pass

        return None

    def _create_forced_decision(self, route_type: RouteType) -> RouteDecision:
        """
        创建强制路由决策

        Args:
            route_type: 强制的路由类型

        Returns:
            路由决策
        """
        return RouteDecision(
            route_type=route_type,
            confidence=1.0,
            reason=f"强制使用 {route_type.value} 模式",
            use_knowledge_base=route_type in [RouteType.KNOWLEDGE_BASE, RouteType.HYBRID],
            use_web_search=route_type in [RouteType.WEB_SEARCH, RouteType.HYBRID]
        )

    def route_from_user_preference(
        self,
        web_search_enabled: bool,
        knowledge_base_enabled: bool = True
    ) -> RouteType:
        """
        根据用户偏好设置确定路由类型

        Args:
            web_search_enabled: 用户是否启用联网搜索
            knowledge_base_enabled: 是否启用知识库（默认启用）

        Returns:
            路由类型
        """
        if web_search_enabled and knowledge_base_enabled:
            return RouteType.HYBRID
        elif web_search_enabled:
            return RouteType.WEB_SEARCH
        elif knowledge_base_enabled:
            return RouteType.KNOWLEDGE_BASE
        else:
            return RouteType.DIRECT_ANSWER


# 全局路由器实例（懒加载）
_router_instance: Optional[QueryRouter] = None


def get_router(
    enable_auto_routing: bool = True,
    **kwargs
) -> QueryRouter:
    """
    获取路由器实例（单例模式）

    Args:
        enable_auto_routing: 是否启用自动路由
        **kwargs: 其他配置参数

    Returns:
        QueryRouter 实例
    """
    global _router_instance

    if _router_instance is None:
        _router_instance = QueryRouter(
            enable_auto_routing=enable_auto_routing,
            **kwargs
        )

    return _router_instance
