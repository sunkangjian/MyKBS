from typing import List, Dict, Any, Optional, AsyncGenerator
import time
import json
import re
from datetime import datetime

from langchain_deepseek import ChatDeepSeek
from langchain_core.prompts import PromptTemplate
from langchain_core.messages import HumanMessage

from .database import vector_db
from .config import settings
from .conversation_memory import memory_manager
from .web_search import WebSearchTool
from .reranker import Reranker
from .query_rewriter import QueryRewriter
from .query_router import QueryRouter, RouteType, RouteDecision


class SimpleRAGEngine:
    """简化的RAG问答引擎"""

    def __init__(self):
        """初始化简化RAG引擎"""
        # LLM 基础配置
        self.llm_config = {
            "model": settings.model_name,
            "temperature": settings.model_temperature,
            "openai_api_key": settings.openai_api_key,
            "openai_api_base": settings.openai_base_url,
        }

        # DeepSeek-R1 特殊标记的正则模式（仅过滤标签本身，不过滤内容）
        self.thinking_tag_pattern = re.compile(
            r'<\|begin▁of▁thinking\|>|<\|end▁of▁thinking\|>|'
            r'<\\?/?(?:begin|end)(?:Human|Assistant|Context|Think|Thought|Response|Output|Answer)[^>]*>:?|'
            r'</?think>'
        )

        # 联网搜索工具
        self.web_search_tool = WebSearchTool()

        # Reranker（懒加载）
        self._reranker: Optional[Reranker] = None

        # Query 改写器（懒加载）
        self._query_rewriter: Optional[QueryRewriter] = None

        # 智能路由器（懒加载）
        self._query_router: Optional[QueryRouter] = None

        # 系统提示词
        self.system_prompt = """你是一个专业的智能知识库助手，具备长期记忆能力。请基于提供的上下文信息和对话记忆来回答用户的问题。

要求：
1. 优先基于提供的上下文信息回答问题，合理利用对话记忆中的相关信息
2. 如果上下文中没有相关信息，但对话记忆中有相关内容，可以基于记忆回答
3. 如果两者都没有相关信息，请明确说明"根据提供的资料和对话记忆无法回答该问题"
4. 回答要准确、简洁、有条理
5. 使用中文回答
6. 可以适当引用上下文中的具体信息
7. 如果用户之前问过类似问题，可以引用之前的对话内容
8. 保持对话的连贯性和上下文理解

对话记忆：
{memory_context}

上下文信息：
{context}

问题：{question}
"""

        # 带联网搜索的系统提示词
        self.system_prompt_with_web = """你是一个专业的智能知识库助手，具备长期记忆能力和联网搜索能力。请基于提供的上下文信息、对话记忆和联网搜索结果来回答用户的问题。

要求：
1. 综合利用知识库内容、对话记忆和联网搜索结果来回答问题
2. 如果知识库中有相关信息，优先使用知识库内容
3. 对于最新资讯、实时数据等问题，参考联网搜索结果
4. 回答要准确、简洁、有条理
5. 使用中文回答
6. 如果引用了联网搜索的内容，请在回答末尾标注信息来源
7. 保持对话的连贯性和上下文理解

对话记忆：
{memory_context}

知识库内容：
{context}

联网搜索结果：
{web_context}

问题：{question}
"""

        self.prompt_template = PromptTemplate(
            template=self.system_prompt,
            input_variables=["memory_context", "context", "question"]
        )

        self.prompt_template_with_web = PromptTemplate(
            template=self.system_prompt_with_web,
            input_variables=["memory_context", "context", "web_context", "question"]
        )

        # 当前会话ID
        self.current_session_id = None

    def _get_llm(self, streaming: bool = False, deep_thinking: bool = False) -> ChatDeepSeek:
        """
        获取 LLM 实例

        Args:
            streaming: 是否使用流式输出
            deep_thinking: 是否启用深度思考模式

        Returns:
            ChatDeepSeek 实例
        """
        # 基础配置
        llm_kwargs = {
            "model": settings.model_name,
            "api_key": settings.openai_api_key or "ollama",
            "api_base": settings.openai_base_url,
            "temperature": settings.model_temperature,
            "streaming": streaming,
        }

        # 对于深度思考模式，适当提高温度以获得更丰富的思考内容
        if deep_thinking and settings.model_temperature < 0.3:
            llm_kwargs["temperature"] = 0.3

        return ChatDeepSeek(**llm_kwargs)

    def _filter_thinking_tags(self, content: str) -> str:
        """
        过滤 DeepSeek-R1 模型的特殊标记

        Args:
            content: 原始内容

        Returns:
            过滤后的内容
        """
        return self.thinking_tag_pattern.sub('', content)

    def _get_reranker(self) -> Optional[Reranker]:
        """
        获取 Reranker 实例（懒加载）

        Returns:
            Reranker 实例，如果未启用则返回 None
        """
        if not settings.rerank_enabled:
            return None

        if self._reranker is None:
            use_api = bool(settings.rerank_api_url)
            self._reranker = Reranker(
                model_name=settings.rerank_model,
                api_url=settings.rerank_api_url or None,
                api_key=settings.rerank_api_key or None,
                use_api=use_api,
                top_n=settings.rerank_top_n
            )
            print(f"[RAG] Reranker 初始化完成: model={settings.rerank_model}, use_api={use_api}")

        return self._reranker

    def _get_query_rewriter(self) -> Optional[QueryRewriter]:
        """
        获取 Query 改写器实例（懒加载）

        Returns:
            QueryRewriter 实例，如果未启用则返回 None
        """
        if not settings.query_rewrite_enabled:
            return None

        if self._query_rewriter is None:
            self._query_rewriter = QueryRewriter(
                enable_sub_queries=settings.query_rewrite_sub_queries,
                max_sub_queries=settings.query_rewrite_max_sub_queries
            )
            print(f"[RAG] Query 改写器初始化完成")

        return self._query_rewriter

    async def _rewrite_query(self, question: str, memory_context: str) -> str:
        """
        改写查询（如果启用）

        Args:
            question: 原始查询
            memory_context: 对话记忆上下文

        Returns:
            改写后的查询（如果未启用则返回原查询）
        """
        rewriter = self._get_query_rewriter()
        if rewriter and memory_context and memory_context != "无相关记忆":
            result = await rewriter.rewrite(question, memory_context)
            return result.rewritten_query
        return question

    def _get_query_router(self) -> Optional[QueryRouter]:
        """
        获取智能路由器实例（懒加载）

        Returns:
            QueryRouter 实例，如果未启用则返回 None
        """
        if not settings.smart_routing_enabled:
            return None

        if self._query_router is None:
            self._query_router = QueryRouter(
                enable_auto_routing=settings.smart_routing_auto
            )
            print(f"[RAG] 智能路由器初始化完成: auto={settings.smart_routing_auto}")

        return self._query_router

    async def _get_route_decision(
        self,
        question: str,
        memory_context: str,
        user_web_search: bool = False
    ) -> RouteDecision:
        """
        获取路由决策

        Args:
            question: 用户问题
            memory_context: 对话记忆上下文
            user_web_search: 用户是否手动启用联网搜索

        Returns:
            路由决策
        """
        router = self._get_query_router()

        # 如果用户手动启用联网搜索，使用混合模式
        if user_web_search:
            return RouteDecision(
                route_type=RouteType.HYBRID,
                confidence=1.0,
                reason="用户手动启用联网搜索",
                use_knowledge_base=True,
                use_web_search=True
            )

        # 如果未启用智能路由，使用默认的知识库模式
        if router is None:
            return RouteDecision(
                route_type=RouteType.KNOWLEDGE_BASE,
                confidence=1.0,
                reason="智能路由未启用，使用知识库模式",
                use_knowledge_base=True,
                use_web_search=False
            )

        # 使用智能路由
        try:
            decision = await router.route(question, memory_context)
            return decision
        except Exception as e:
            print(f"[RAG] 路由决策失败: {e}，使用默认知识库模式")
            return RouteDecision(
                route_type=RouteType.KNOWLEDGE_BASE,
                confidence=0.5,
                reason=f"路由失败: {e}",
                use_knowledge_base=True,
                use_web_search=False
            )

    async def _retrieve_and_rerank(self, question: str, k: int = 5) -> List[Any]:
        """
        检索并重排序文档

        Args:
            question: 查询问题
            k: 最终返回的文档数

        Returns:
            重排序后的文档列表
        """
        reranker = self._get_reranker()

        if reranker:
            # 使用 Rerank：先检索更多文档，再重排序
            initial_k = settings.rerank_initial_k
            retriever = vector_db.vectorstore.as_retriever(
                search_type="similarity",
                search_kwargs={"k": initial_k}
            )
            source_documents = await retriever.ainvoke(question)
            print(f"[RAG] 初始检索到 {len(source_documents)} 个文档，准备 Rerank")

            if source_documents:
                # 重排序
                rerank_results = await reranker.rerank(
                    query=question,
                    documents=source_documents,
                    top_n=k
                )
                # 提取重排序后的文档
                reranked_docs = [r.document for r in rerank_results]
                print(f"[RAG] Rerank 完成，返回 {len(reranked_docs)} 个文档，分数: {[round(r.score, 3) for r in rerank_results]}")
                return reranked_docs

            return source_documents
        else:
            # 不使用 Rerank：直接检索
            retriever = vector_db.vectorstore.as_retriever(
                search_type="similarity",
                search_kwargs={"k": k}
            )
            source_documents = await retriever.ainvoke(question)
            print(f"[RAG] 检索到 {len(source_documents)} 个文档（未使用 Rerank）")
            return source_documents

    async def query(self, question: str, use_conversation: bool = False, session_id: str = None) -> Dict[str, Any]:
        """
        查询知识库

        Args:
            question: 用户问题
            use_conversation: 是否使用对话模式
            session_id: 会话ID，用于记忆管理

        Returns:
            包含答案和来源的字典
        """
        start_time = time.time()

        # 调试日志
        print(f"[RAG Query] use_conversation={use_conversation}, session_id={session_id}, current_session_id={self.current_session_id}")

        # 设置或使用当前会话ID
        if session_id:
            self.current_session_id = session_id
        elif not self.current_session_id and use_conversation:
            self.current_session_id = await memory_manager.start_conversation()

        print(f"[RAG Query] 最终使用的 session_id: {self.current_session_id}")

        try:
            # 获取相关记忆
            memory_context = ""
            if use_conversation and self.current_session_id:
                memory_context = await memory_manager.get_relevant_memory(
                    self.current_session_id, question
                )

            # Query 改写（结合对话上下文优化检索）
            search_query = await self._rewrite_query(question, memory_context)

            # 检索并重排序文档
            source_documents = await self._retrieve_and_rerank(search_query, k=5)

            # 使用文档链生成答案
            context = "\n\n".join([doc.page_content for doc in source_documents])

            # 格式化提示词
            formatted_prompt = self.prompt_template.format(
                memory_context=memory_context or "无相关记忆",
                context=context,
                question=question
            )

            # 调用LLM生成答案
            llm = self._get_llm(streaming=False)
            response = await llm.ainvoke(formatted_prompt)
            answer = response.content

            # 保存对话记录到记忆中
            if use_conversation and self.current_session_id:
                print(f"[RAG Query] 保存对话到会话 {self.current_session_id}")
                await memory_manager.add_exchange(
                    self.current_session_id, question, answer
                )
                print(f"[RAG Query] 对话保存完成")
            else:
                print(f"[RAG Query] 跳过保存对话: use_conversation={use_conversation}, session_id={self.current_session_id}")

            # 处理来源文档
            sources = []
            for doc in source_documents:
                source_info = {
                    "content": doc.page_content[:500] + "..." if len(doc.page_content) > 500 else doc.page_content,
                    "metadata": doc.metadata
                }
                sources.append(source_info)

            # 计算响应时间
            response_time = round((time.time() - start_time) * 1000, 2)

            return {
                "answer": answer,
                "sources": sources,
                "question": question,
                "response_time_ms": response_time,
                "timestamp": datetime.now().isoformat(),
                "use_conversation": use_conversation,
                "session_id": self.current_session_id,
                "memory_context": memory_context
            }

        except Exception as e:
            return {
                "answer": f"查询出错：{str(e)}",
                "sources": [],
                "question": question,
                "response_time_ms": round((time.time() - start_time) * 1000, 2),
                "timestamp": datetime.now().isoformat(),
                "use_conversation": use_conversation,
                "session_id": self.current_session_id,
                "error": True
            }

    async def query_stream(self, question: str, use_conversation: bool = False, session_id: str = None, deep_thinking: bool = False, web_search: bool = False, auto_route: bool = True) -> AsyncGenerator[str, None]:
        """
        流式查询知识库

        Args:
            question: 用户问题
            use_conversation: 是否使用对话模式
            session_id: 会话ID，用于记忆管理
            deep_thinking: 是否使用深度思考模式
            web_search: 是否启用联网搜索（用户手动开启）
            auto_route: 是否启用智能路由（自动决定是否使用联网搜索等）

        Yields:
            SSE格式的数据块
        """
        start_time = time.time()

        # 调试日志
        print(f"[query_stream] 开始: use_conversation={use_conversation}, session_id={session_id}, deep_thinking={deep_thinking}, web_search={web_search}, auto_route={auto_route}")

        # 设置或使用当前会话ID
        if session_id:
            self.current_session_id = session_id
        elif not self.current_session_id and use_conversation:
            self.current_session_id = await memory_manager.start_conversation()

        print(f"[query_stream] 使用的session_id: {self.current_session_id}")

        try:
            # 获取相关记忆
            memory_context = ""
            if use_conversation and self.current_session_id:
                memory_context = await memory_manager.get_relevant_memory(
                    self.current_session_id, question
                )
            print(f"[query_stream] 获取记忆完成")

            # 智能路由决策
            route_decision = None
            actual_web_search = web_search
            use_knowledge_base = True

            if auto_route and settings.smart_routing_enabled:
                route_decision = await self._get_route_decision(question, memory_context, web_search)
                actual_web_search = route_decision.use_web_search
                use_knowledge_base = route_decision.use_knowledge_base

                # 发送路由决策状态
                route_status = {
                    "type": "route_decision",
                    "route_type": route_decision.route_type.value,
                    "confidence": route_decision.confidence,
                    "reason": route_decision.reason,
                    "use_knowledge_base": use_knowledge_base,
                    "use_web_search": actual_web_search
                }
                yield f"data: {json.dumps(route_status, ensure_ascii=False)}\n\n"
                print(f"[query_stream] 路由决策: {route_decision.route_type.value} (confidence={route_decision.confidence})")

            # Query 改写（结合对话上下文优化检索）
            search_query = await self._rewrite_query(question, memory_context)

            # 检索知识库文档（如果需要）
            source_documents = []
            context = ""
            if use_knowledge_base:
                source_documents = await self._retrieve_and_rerank(search_query, k=5)
                print(f"[query_stream] 检索到 {len(source_documents)} 个文档")
                context = "\n\n".join([doc.page_content for doc in source_documents])
            else:
                print(f"[query_stream] 跳过知识库检索（路由决策）")

            # 联网搜索（如果需要）
            web_context = ""
            web_search_results = []
            if actual_web_search:
                print(f"[query_stream] 开始联网搜索: {question}")
                # 发送搜索状态
                search_status = {
                    "type": "web_search_status",
                    "status": "searching",
                    "message": "正在联网搜索..."
                }
                yield f"data: {json.dumps(search_status, ensure_ascii=False)}\n\n"

                try:
                    # 执行搜索
                    web_search_results = await self.web_search_tool.search(question, max_results=5)
                    print(f"[query_stream] 搜索到 {len(web_search_results)} 个结果")

                    if web_search_results:
                        # 获取部分网页内容
                        web_contents = []
                        for i, result in enumerate(web_search_results[:3]):  # 只获取前3个结果的内容
                            content = await self.web_search_tool.fetch_page_content(result['url'], max_length=1500)
                            if content:
                                web_contents.append(f"【{result['title']}】\n来源: {result['url']}\n内容: {content}")
                            elif result.get('snippet'):
                                web_contents.append(f"【{result['title']}】\n来源: {result['url']}\n摘要: {result['snippet']}")

                        web_context = "\n\n".join(web_contents) if web_contents else "未获取到有效的网页内容"

                        # 发送搜索完成状态
                        search_status = {
                            "type": "web_search_status",
                            "status": "completed",
                            "message": f"找到 {len(web_search_results)} 个相关结果",
                            "results": web_search_results
                        }
                        yield f"data: {json.dumps(search_status, ensure_ascii=False)}\n\n"
                    else:
                        web_context = "联网搜索未找到相关结果"
                        search_status = {
                            "type": "web_search_status",
                            "status": "no_results",
                            "message": "未找到相关搜索结果"
                        }
                        yield f"data: {json.dumps(search_status, ensure_ascii=False)}\n\n"

                except Exception as e:
                    print(f"[query_stream] 联网搜索失败: {e}")
                    web_context = f"联网搜索失败: {str(e)}"
                    search_status = {
                        "type": "web_search_status",
                        "status": "error",
                        "message": f"搜索失败: {str(e)}"
                    }
                    yield f"data: {json.dumps(search_status, ensure_ascii=False)}\n\n"

            # 格式化提示词
            if actual_web_search and web_context:
                formatted_prompt = self.prompt_template_with_web.format(
                    memory_context=memory_context or "无相关记忆",
                    context=context or "无知识库内容",
                    web_context=web_context,
                    question=question
                )
            else:
                formatted_prompt = self.prompt_template.format(
                    memory_context=memory_context or "无相关记忆",
                    context=context or "无相关知识库内容",
                    question=question
                )
            print(f"[query_stream] 提示词准备完成，深度思考模式: {deep_thinking}, 联网搜索: {actual_web_search}")

            # 处理来源文档
            sources = []
            for doc in source_documents:
                source_info = {
                    "content": doc.page_content[:500] + "..." if len(doc.page_content) > 500 else doc.page_content,
                    "metadata": doc.metadata
                }
                sources.append(source_info)

            # 先发送元数据（来源信息等）
            meta_data = {
                "type": "meta",
                "sources": sources,
                "session_id": self.current_session_id,
                "question": question,
                "deep_thinking": deep_thinking,
                "web_search": actual_web_search,
                "web_search_results": web_search_results if actual_web_search else [],
                "route_decision": {
                    "route_type": route_decision.route_type.value if route_decision else "knowledge_base",
                    "confidence": route_decision.confidence if route_decision else 1.0,
                    "reason": route_decision.reason if route_decision else "默认模式"
                } if route_decision or auto_route else None
            }
            print(f"[query_stream] 发送meta数据")
            yield f"data: {json.dumps(meta_data, ensure_ascii=False)}\n\n"

            # 流式生成答案
            print(f"[query_stream] 开始LLM流式生成... deep_thinking={deep_thinking}")
            full_answer = ""
            full_thinking = ""
            chunk_count = 0

            # 用于追踪是否在思考标签内部（处理跨 chunk 的思考内容）
            in_thinking_block = False
            thinking_buffer = ""

            # 使用 LangChain ChatDeepSeek
            print(f"[query_stream] 使用 ChatDeepSeek，深度思考模式: {deep_thinking}")
            llm = self._get_llm(streaming=True, deep_thinking=deep_thinking)
            messages = [HumanMessage(content=formatted_prompt)]

            async for chunk in llm.astream(messages):
                chunk_count += 1

                # 从 additional_kwargs 获取 reasoning_content（思考内容）
                # DeepSeek-R1 可能通过多种字段返回思考内容
                reasoning_content = (
                    chunk.additional_kwargs.get('reasoning_content', '') or
                    chunk.additional_kwargs.get('thinking', '') or
                    chunk.additional_kwargs.get('reasoning', '')
                )

                # 调试输出：打印 additional_kwargs 内容以便排查
                if chunk_count <= 3 and deep_thinking:
                    print(f"[query_stream] chunk #{chunk_count} additional_kwargs: {chunk.additional_kwargs}")

                if reasoning_content and deep_thinking:
                    full_thinking += reasoning_content
                    chunk_data = {
                        "type": "thinking",
                        "content": reasoning_content
                    }
                    yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"

                # 处理回答内容
                if chunk.content:
                    content_text = chunk.content

                    # 处理可能跨越多个 chunk 的 <think> 标签
                    if deep_thinking:
                        result_text = ""
                        i = 0
                        while i < len(content_text):
                            if in_thinking_block:
                                # 在思考块内，查找结束标签
                                end_idx = content_text.find('</think>', i)
                                if end_idx != -1:
                                    # 找到结束标签
                                    thinking_buffer += content_text[i:end_idx]
                                    # 发送思考内容
                                    if thinking_buffer:
                                        full_thinking += thinking_buffer
                                        chunk_data = {
                                            "type": "thinking",
                                            "content": thinking_buffer
                                        }
                                        yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"
                                        thinking_buffer = ""
                                    in_thinking_block = False
                                    i = end_idx + len('</think>')
                                else:
                                    # 没有结束标签，继续缓冲
                                    thinking_buffer += content_text[i:]
                                    break
                            else:
                                # 不在思考块内，查找开始标签
                                start_idx = content_text.find('<think>', i)
                                if start_idx != -1:
                                    # 找到开始标签，先输出之前的内容
                                    before_think = content_text[i:start_idx]
                                    if before_think:
                                        result_text += before_think
                                    in_thinking_block = True
                                    i = start_idx + len('<think>')
                                else:
                                    # 没有开始标签，输出剩余内容
                                    result_text += content_text[i:]
                                    break

                        content_text = result_text

                    if content_text:
                        full_answer += content_text
                        chunk_data = {
                            "type": "content",
                            "content": content_text
                        }
                        yield f"data: {json.dumps(chunk_data, ensure_ascii=False)}\n\n"

            print(f"[query_stream] LLM生成完成，共 {chunk_count} 个chunk, thinking长度: {len(full_thinking)}, answer长度: {len(full_answer)}")

            # 注意：对话保存已移至 api.py 的 generate_and_save() 中的 finally 块
            # 这里不再保存，避免重复

            # 发送完成信号
            response_time = round((time.time() - start_time) * 1000, 2)
            done_data = {
                "type": "done",
                "response_time_ms": response_time,
                "timestamp": datetime.now().isoformat()
            }
            yield f"data: {json.dumps(done_data, ensure_ascii=False)}\n\n"

        except Exception as e:
            error_data = {
                "type": "error",
                "error": str(e)
            }
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"

    async def search_documents(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        搜索相关文档

        Args:
            query: 查询文本
            k: 返回文档数量

        Returns:
            相关文档列表
        """
        try:
            documents = vector_db.search_documents(query, k=k)

            results = []
            for doc in documents:
                result = {
                    "content": doc.page_content,
                    "metadata": doc.metadata
                }
                results.append(result)

            return results

        except Exception as e:
            raise Exception(f"搜索文档失败: {str(e)}")

    async def search_documents_with_scores(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        搜索相关文档并返回相似度分数

        Args:
            query: 查询文本
            k: 返回文档数量

        Returns:
            包含相似度分数的文档列表
        """
        try:
            doc_scores = vector_db.search_documents_with_score(query, k=k)

            results = []
            for doc, score in doc_scores:
                result = {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "similarity_score": float(1 - score)  # 转换为相似度分数，越接近1越相似
                }
                results.append(result)

            return results

        except Exception as e:
            raise Exception(f"搜索文档失败: {str(e)}")

    def clear_conversation_memory(self, session_id: str = None):
        """清空对话记忆"""
        if session_id:
            memory_manager.clear_session(session_id)
        elif self.current_session_id:
            memory_manager.clear_session(self.current_session_id)
            self.current_session_id = None

    def get_conversation_history(self, session_id: str = None) -> List[Dict[str, Any]]:
        """获取对话历史"""
        target_session_id = session_id or self.current_session_id
        if target_session_id:
            return memory_manager.get_conversation_history(target_session_id)
        return []

    async def start_new_conversation(self, user_id: str = "default", title: str = None) -> str:
        """开始新的对话会话"""
        self.current_session_id = await memory_manager.start_conversation(user_id, title)
        return self.current_session_id

    async def generate_conversation_summary(self, session_id: str = None) -> str:
        """生成会话摘要"""
        target_session_id = session_id or self.current_session_id
        if target_session_id:
            return await memory_manager.generate_session_summary(target_session_id)
        return ""

    def get_recent_conversations(self, user_id: str = "default", limit: int = 10, offset: int = 0) -> List[Dict[str, Any]]:
        """获取最近的对话会话"""
        return memory_manager.get_recent_sessions(user_id, limit, offset)

    def get_conversations_count(self, user_id: str = "default") -> int:
        """获取对话会话总数"""
        return memory_manager.db.get_sessions_count(user_id)

    async def search_knowledge_points(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """搜索历史知识点"""
        return memory_manager.db.search_knowledge_points(query, limit)

    async def add_documents_to_knowledge_base(self, documents: List, metadata: Optional[Dict[str, Any]] = None) -> List[str]:
        """
        添加文档到知识库

        Args:
            documents: 文档列表
            metadata: 额外的元数据

        Returns:
            添加的文档ID列表
        """
        try:
            if metadata:
                for doc in documents:
                    doc.metadata.update(metadata)

            return vector_db.add_documents(documents)
        except Exception as e:
            raise Exception(f"添加文档失败: {str(e)}")

    async def delete_documents_from_knowledge_base(self, doc_ids: List[str]) -> bool:
        """
        从知识库删除文档

        Args:
            doc_ids: 文档ID列表

        Returns:
            是否删除成功
        """
        try:
            vector_db.delete_documents(doc_ids)
            return True
        except Exception as e:
            raise Exception(f"删除文档失败: {str(e)}")

    def get_knowledge_base_stats(self) -> Dict[str, Any]:
        """获取知识库统计信息"""
        try:
            doc_count = vector_db.get_document_count()
            return {
                "total_documents": doc_count,
                "embedding_model": settings.embedding_model,
                "chat_model": settings.model_name,
                "last_updated": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "total_documents": 0,
                "error": str(e)
            }

    async def similarity_search(self, query: str, k: int = 5, filter_dict: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        相似度搜索

        Args:
            query: 查询文本
            k: 返回结果数量
            filter_dict: 过滤条件

        Returns:
            相似文档列表
        """
        try:
            documents = vector_db.search_documents(query, k=k, filter_dict=filter_dict)

            results = []
            for doc in documents:
                result = {
                    "content": doc.page_content,
                    "metadata": doc.metadata
                }
                results.append(result)

            return results

        except Exception as e:
            raise Exception(f"相似度搜索失败: {str(e)}")

    def update_system_prompt(self, new_prompt: str):
        """
        更新系统提示词

        Args:
            new_prompt: 新的系统提示词
        """
        self.system_prompt = new_prompt
        self.prompt_template = PromptTemplate(
            template=self.system_prompt,
            input_variables=["memory_context", "context", "question"]
        )


# 创建全局RAG引擎实例
rag_engine = SimpleRAGEngine()