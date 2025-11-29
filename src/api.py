from typing import List, Dict, Any, Optional
import time
from datetime import datetime
import traceback

from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Form
from fastapi.responses import JSONResponse

from .models import (
    QueryRequest, QueryResponse, DocumentUploadResponse, DocumentInfo,
    SearchRequest, SearchResponse, SearchResult, ConversationResponse,
    ConversationHistory, KnowledgeBaseStats, SystemConfigUpdate,
    HealthCheckResponse, ErrorResponse, BatchDocumentRequest,
    BatchDocumentResponse, FeedbackRequest, DocumentDeleteRequest,
    DocumentUpdateRequest
)
from .rag_engine import rag_engine
from .document_processor import doc_manager
from .database import vector_db
from .config import settings


# 创建API路由
router = APIRouter()


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """系统健康检查"""
    try:
        # 检查向量数据库状态
        doc_count = vector_db.get_document_count()
        db_status = "healthy" if doc_count >= 0 else "error"

        return HealthCheckResponse(
            status="healthy",
            service=settings.app_name,
            version=settings.app_version,
            database_status=db_status
        )
    except Exception as e:
        return HealthCheckResponse(
            status="error",
            service=settings.app_name,
            version=settings.app_version,
            database_status=f"error: {str(e)}"
        )


@router.post("/query", response_model=QueryResponse)
async def query_knowledge_base(request: QueryRequest):
    """查询知识库"""
    try:
        response = await rag_engine.query(
            question=request.question,
            use_conversation=request.use_conversation
        )
        return QueryResponse(**response)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"查询失败: {str(e)}"
        )


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(file: UploadFile = File(...), category: str = Form(default="default")):
    """上传文档到知识库"""
    try:
        # 检查文件类型
        if not doc_manager.file_processor.is_allowed_file(file.filename):
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {file.filename}"
            )

        # 读取文件内容
        file_content = await file.read()

        # 检查文件大小
        max_size = settings.max_file_size_mb * 1024 * 1024
        if len(file_content) > max_size:
            raise HTTPException(
                status_code=400,
                detail=f"文件大小超过限制 ({settings.max_file_size_mb}MB)"
            )

        # 保存文件
        file_path = doc_manager.save_uploaded_file(file_content, file.filename)

        # 处理文档
        metadata = {
            "category": category,
            "upload_time": datetime.now().isoformat(),
            "original_filename": file.filename
        }

        documents = doc_manager.process_file(file_path, metadata)

        # 添加到向量数据库
        doc_ids = await rag_engine.add_documents_to_knowledge_base(
            documents, metadata
        )

        # 获取文件信息
        file_info = doc_manager.get_file_info(file_path)

        return DocumentUploadResponse(
            success=True,
            message=f"文档 {file.filename} 上传成功，已添加 {len(doc_ids)} 个文档块到知识库",
            doc_ids=doc_ids,
            file_info=file_info
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"上传文档失败: {str(e)}"
        )


@router.post("/batch-upload", response_model=BatchDocumentResponse)
async def batch_upload_texts(request: BatchDocumentRequest):
    """批量上传文本内容"""
    try:
        doc_ids = []
        errors = []
        success_count = 0

        for i, text in enumerate(request.texts):
            try:
                # 获取对应的元数据
                metadata = {}
                if request.metadata_list and i < len(request.metadata_list):
                    metadata = request.metadata_list[i]

                # 添加通用元数据
                metadata.update({
                    "category": request.category,
                    "upload_time": datetime.now().isoformat(),
                    "batch_upload": True,
                    "batch_index": i
                })

                # 处理文本
                documents = doc_manager.process_text_content(text, metadata)

                # 添加到向量数据库
                batch_doc_ids = await rag_engine.add_documents_to_knowledge_base(
                    documents, metadata
                )
                doc_ids.extend(batch_doc_ids)
                success_count += 1

            except Exception as e:
                errors.append(f"处理文本 {i+1} 失败: {str(e)}")

        failed_count = len(request.texts) - success_count

        return BatchDocumentResponse(
            success_count=success_count,
            failed_count=failed_count,
            doc_ids=doc_ids,
            errors=errors
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"批量上传失败: {str(e)}"
        )


@router.post("/search", response_model=SearchResponse)
async def search_documents(request: SearchRequest):
    """搜索文档"""
    try:
        start_time = time.time()

        if request.include_scores:
            doc_scores = await rag_engine.search_documents_with_scores(
                query=request.query,
                k=request.k
            )
            results = [
                SearchResult(
                    content=doc["content"],
                    metadata=doc["metadata"],
                    similarity_score=doc.get("similarity_score")
                )
                for doc in doc_scores
            ]
        else:
            docs = await rag_engine.search_documents(
                query=request.query,
                k=request.k
            )
            results = [
                SearchResult(
                    content=doc["content"],
                    metadata=doc["metadata"]
                )
                for doc in docs
            ]

        response_time = round((time.time() - start_time) * 1000, 2)

        return SearchResponse(
            results=results,
            query=request.query,
            total_found=len(results),
            response_time_ms=response_time
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"搜索失败: {str(e)}"
        )


@router.get("/conversation", response_model=ConversationResponse)
async def get_conversation_history():
    """获取对话历史"""
    try:
        history = rag_engine.get_conversation_history()

        conversation_history = []
        for msg in history:
            conversation_history.append(
                ConversationHistory(
                    role=msg["role"],
                    content=msg["content"],
                    timestamp=datetime.now()
                )
            )

        return ConversationResponse(
            history=conversation_history,
            total_messages=len(conversation_history)
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取对话历史失败: {str(e)}"
        )


@router.delete("/conversation")
async def clear_conversation_history():
    """清空对话历史"""
    try:
        rag_engine.clear_conversation_memory()
        return {"message": "对话历史已清空"}
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"清空对话历史失败: {str(e)}"
        )


@router.get("/stats", response_model=KnowledgeBaseStats)
async def get_knowledge_base_stats():
    """获取知识库统计信息"""
    try:
        stats = rag_engine.get_knowledge_base_stats()
        return KnowledgeBaseStats(**stats)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取统计信息失败: {str(e)}"
        )


@router.get("/documents", response_model=List[DocumentInfo])
async def list_uploaded_documents():
    """列出已上传的文档"""
    try:
        files = doc_manager.list_uploaded_files()
        return [
            DocumentInfo(
                name=file_info["name"],
                path=file_info["path"],
                size=file_info["size"],
                extension=file_info["extension"],
                hash=file_info["hash"],
                created_time=file_info.get("created_time"),
                modified_time=file_info.get("modified_time")
            )
            for file_info in files
        ]
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取文档列表失败: {str(e)}"
        )


@router.delete("/documents")
async def delete_documents(request: DocumentDeleteRequest):
    """删除文档"""
    try:
        if not request.confirm:
            raise HTTPException(
                status_code=400,
                detail="需要确认删除操作"
            )

        # 从向量数据库删除
        await rag_engine.delete_documents_from_knowledge_base(request.doc_ids)

        return {
            "message": f"成功删除 {len(request.doc_ids)} 个文档",
            "deleted_count": len(request.doc_ids)
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除文档失败: {str(e)}"
        )


@router.put("/documents")
async def update_document(request: DocumentUpdateRequest):
    """更新文档"""
    try:
        # 获取现有文档
        existing_docs = vector_db.search_documents("", k=1000)

        # 找到要更新的文档
        target_doc = None
        for doc in existing_docs:
            if doc.metadata.get("doc_id") == request.doc_id:
                target_doc = doc
                break

        if not target_doc:
            raise HTTPException(
                status_code=404,
                detail=f"文档 {request.doc_id} 不存在"
            )

        # 创建新文档
        metadata = target_doc.metadata
        if request.metadata:
            metadata.update(request.metadata)

        new_doc = Document(
            page_content=request.content,
            metadata=metadata
        )

        # 更新向量数据库
        vector_db.update_documents([new_doc], [request.doc_id])

        return {
            "message": f"文档 {request.doc_id} 更新成功",
            "doc_id": request.doc_id
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新文档失败: {str(e)}"
        )


@router.post("/feedback")
async def submit_feedback(request: FeedbackRequest):
    """提交用户反馈"""
    try:
        # 这里可以保存反馈到数据库或日志
        feedback_data = {
            "question": request.question,
            "answer": request.answer,
            "rating": request.rating,
            "feedback_text": request.feedback_text,
            "improvement_suggestions": request.improvement_suggestions,
            "timestamp": datetime.now().isoformat()
        }

        # TODO: 实现反馈保存逻辑
        # 例如：保存到数据库、发送到监控系统等

        return {
            "message": "感谢您的反馈！",
            "feedback_id": f"fb_{int(time.time())}"
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"提交反馈失败: {str(e)}"
        )


@router.put("/config")
async def update_system_config(request: SystemConfigUpdate):
    """更新系统配置"""
    try:
        updates = {}

        if request.system_prompt:
            rag_engine.update_system_prompt(request.system_prompt)
            updates["system_prompt"] = "已更新"

        if request.chunk_size:
            # 重新创建文本分割器
            doc_manager.text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=request.chunk_size,
                chunk_overlap=doc_manager.text_splitter._chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", " ", ""]
            )
            updates["chunk_size"] = request.chunk_size

        if request.chunk_overlap:
            doc_manager.text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=doc_manager.text_splitter._chunk_size,
                chunk_overlap=request.chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", " ", ""]
            )
            updates["chunk_overlap"] = request.chunk_overlap

        return {
            "message": "系统配置更新成功",
            "updates": updates
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新配置失败: {str(e)}"
        )


@router.get("/config")
async def get_system_config():
    """获取当前系统配置"""
    try:
        return {
            "app_name": settings.app_name,
            "app_version": settings.app_version,
            "model_name": settings.model_name,
            "embedding_model": settings.embedding_model,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "max_file_size_mb": settings.max_file_size_mb,
            "debug": settings.debug
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取配置失败: {str(e)}"
        )


@router.delete("/database/reset")
async def reset_database():
    """重置数据库（危险操作）"""
    try:
        vector_db.clear_database()
        rag_engine.clear_conversation_memory()

        return {
            "message": "数据库已重置",
            "warning": "所有文档和对话历史已清除"
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"重置数据库失败: {str(e)}"
        )