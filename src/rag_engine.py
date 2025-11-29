from typing import List, Dict, Any, Optional
import time
from datetime import datetime

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.prompts import PromptTemplate

from .database import vector_db
from .config import settings


class SimpleRAGEngine:
    """简化的RAG问答引擎"""

    def __init__(self):
        """初始化简化RAG引擎"""
        self.llm = ChatOpenAI(
            model=settings.model_name,
            temperature=0.1,
            openai_api_key=settings.openai_api_key,
            openai_api_base=settings.openai_base_url
        )

        self.embeddings = OpenAIEmbeddings(
            model=settings.embedding_model,
            openai_api_key=settings.openai_api_key,
            openai_api_base=settings.openai_base_url
        )

        # 系统提示词
        self.system_prompt = """你是一个专业的智能知识库助手。请基于提供的上下文信息回答用户的问题。

要求：
1. 严格基于提供的上下文信息回答问题，不要编造答案
2. 如果上下文中没有相关信息，请明确说明"根据提供的资料无法回答该问题"
3. 回答要准确、简洁、有条理
4. 使用中文回答
5. 可以适当引用上下文中的具体信息
6. 如果问题涉及多个方面，请分点回答

上下文信息：
{context}

问题：{question}
"""

        self.prompt_template = PromptTemplate(
            template=self.system_prompt,
            input_variables=["context", "question"]
        )

    async def query(self, question: str, use_conversation: bool = False) -> Dict[str, Any]:
        """
        查询知识库

        Args:
            question: 用户问题
            use_conversation: 是否使用对话模式（简化版本暂不支持）

        Returns:
            包含答案和来源的字典
        """
        start_time = time.time()

        try:
            # 获取相关文档
            retriever = vector_db.vectorstore.as_retriever(
                search_type="similarity",
                search_kwargs={"k": 5}
            )

            # 检索相关文档
            source_documents = await retriever.ainvoke(question)

            # 使用文档链生成答案
            context = "\n\n".join([doc.page_content for doc in source_documents])

            # 格式化提示词
            formatted_prompt = self.prompt_template.format(
                context=context,
                question=question
            )

            # 调用LLM生成答案
            response = await self.llm.ainvoke(formatted_prompt)
            answer = response.content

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
                "use_conversation": use_conversation
            }

        except Exception as e:
            return {
                "answer": f"查询出错：{str(e)}",
                "sources": [],
                "question": question,
                "response_time_ms": round((time.time() - start_time) * 1000, 2),
                "timestamp": datetime.now().isoformat(),
                "use_conversation": use_conversation,
                "error": True
            }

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

    def clear_conversation_memory(self):
        """清空对话记忆（简化版本暂不支持）"""
        pass

    def get_conversation_history(self) -> List[Dict[str, Any]]:
        """获取对话历史（简化版本暂不支持）"""
        return []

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
            input_variables=["context", "question"]
        )


# 创建全局RAG引擎实例
rag_engine = SimpleRAGEngine()