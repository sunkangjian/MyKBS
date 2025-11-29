import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader
from langchain_core.documents import Document
from typing import List, Dict, Any, Optional
import os
from .config import settings


class VectorDatabase:
    """向量数据库管理类"""

    def __init__(self):
        """初始化向量数据库"""
        self.persist_directory = settings.chroma_persist_directory
        self.collection_name = settings.collection_name
        # self.embeddings = OpenAIEmbeddings(
        #     openai_api_key=settings.openai_api_key,
        #     openai_api_base=settings.openai_base_url,
        #     model=settings.embedding_model
        # )
        self.embeddings = HuggingFaceEmbeddings(
            model_name=settings.embedding_model,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )

        # 配置ChromaDB
        chroma_settings = ChromaSettings(
            persist_directory=self.persist_directory,
            anonymized_telemetry=False
        )

        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=chroma_settings
        )

        self.vectorstore = Chroma(
            client=self.client,
            collection_name=self.collection_name,
            embedding_function=self.embeddings
        )

    def add_documents(self, documents: List[Document], ids: Optional[List[str]] = None) -> List[str]:
        """
        添加文档到向量数据库

        Args:
            documents: 要添加的文档列表
            ids: 可选的文档ID列表

        Returns:
            添加的文档ID列表
        """
        try:
            if ids is None:
                ids = [f"doc_{i}" for i in range(len(documents))]

            # 添加元数据
            for i, doc in enumerate(documents):
                if doc.metadata is None:
                    doc.metadata = {}
                doc.metadata['doc_id'] = ids[i]

            return self.vectorstore.add_documents(documents=documents, ids=ids)
        except Exception as e:
            raise Exception(f"添加文档失败: {str(e)}")

    def search_documents(self, query: str, k: int = 5, filter_dict: Optional[Dict[str, Any]] = None) -> List[Document]:
        """
        搜索相关文档

        Args:
            query: 查询文本
            k: 返回结果数量
            filter_dict: 可选的过滤条件

        Returns:
            相关文档列表
        """
        try:
            return self.vectorstore.similarity_search(
                query=query,
                k=k,
                filter=filter_dict
            )
        except Exception as e:
            raise Exception(f"搜索文档失败: {str(e)}")

    def search_documents_with_score(self, query: str, k: int = 5) -> List[tuple]:
        """
        搜索相关文档并返回相似度分数

        Args:
            query: 查询文本
            k: 返回结果数量

        Returns:
            (文档, 相似度分数) 的元组列表
        """
        try:
            return self.vectorstore.similarity_search_with_score(query=query, k=k)
        except Exception as e:
            raise Exception(f"搜索文档失败: {str(e)}")

    def delete_documents(self, ids: List[str]) -> None:
        """
        删除文档

        Args:
            ids: 要删除的文档ID列表
        """
        try:
            self.vectorstore.delete(ids=ids)
        except Exception as e:
            raise Exception(f"删除文档失败: {str(e)}")

    def update_documents(self, documents: List[Document], ids: List[str]) -> None:
        """
        更新文档

        Args:
            documents: 更新的文档列表
            ids: 对应的文档ID列表
        """
        try:
            # 删除原有文档
            self.delete_documents(ids)
            # 添加新文档
            self.add_documents(documents, ids)
        except Exception as e:
            raise Exception(f"更新文档失败: {str(e)}")

    def get_document_count(self) -> int:
        """
        获取文档总数

        Returns:
            文档总数
        """
        try:
            return self.vectorstore._collection.count()
        except Exception as e:
            raise Exception(f"获取文档数量失败: {str(e)}")

    def clear_database(self) -> None:
        """清空数据库"""
        try:
            self.vectorstore.delete_collection()
            # 重新创建向量存储
            self.vectorstore = Chroma(
                client=self.client,
                collection_name=self.collection_name,
                embedding_function=self.embeddings
            )
        except Exception as e:
            raise Exception(f"清空数据库失败: {str(e)}")


class DocumentProcessor:
    """文档处理类"""

    def __init__(self):
        """初始化文档处理器"""
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )

    def process_text(self, text: str, metadata: Dict[str, Any] = None) -> List[Document]:
        """
        处理纯文本

        Args:
            text: 文本内容
            metadata: 元数据

        Returns:
            分割后的文档列表
        """
        if metadata is None:
            metadata = {}

        doc = Document(page_content=text, metadata=metadata)
        return self.text_splitter.split_documents([doc])

    def load_documents_from_directory(self, directory_path: str) -> List[Document]:
        """
        从目录加载文档

        Args:
            directory_path: 目录路径

        Returns:
            加载的文档列表
        """
        try:
            # 使用DirectoryLoader加载多种格式的文档
            loader = DirectoryLoader(
                directory_path,
                glob="**/*.*",
                recursive=True,
                show_progress=True,
                use_multithreading=True
            )
            documents = loader.load()

            # 分割文档
            return self.text_splitter.split_documents(documents)
        except Exception as e:
            raise Exception(f"加载目录文档失败: {str(e)}")


# 创建全局向量数据库实例
vector_db = VectorDatabase()
doc_processor = DocumentProcessor()