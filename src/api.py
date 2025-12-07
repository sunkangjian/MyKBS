from typing import List, Dict, Any, Optional
import time
import json
from datetime import datetime
import traceback

from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Form
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse

from .models import (
    QueryRequest, QueryResponse, DocumentUploadResponse, DocumentInfo,
    SearchRequest, SearchResponse, SearchResult, ConversationResponse,
    ConversationHistory, KnowledgeBaseStats, SystemConfigUpdate,
    HealthCheckResponse, ErrorResponse, BatchDocumentRequest,
    BatchDocumentResponse, FeedbackRequest, DocumentDeleteRequest,
    DocumentUpdateRequest, ConversationSessionRequest, ConversationSessionResponse,
    ConversationHistoryItem, ConversationHistoryResponse, ConversationSummaryRequest,
    ConversationSummaryResponse, KnowledgePointItem, KnowledgeSearchResponse,
    ConversationClearRequest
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
            use_conversation=request.use_conversation,
            session_id=request.session_id
        )
        return QueryResponse(**response)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"查询失败: {str(e)}"
        )


@router.post("/query/stream")
async def query_knowledge_base_stream(request: QueryRequest):
    """流式查询知识库"""
    import asyncio
    from .conversation_memory import memory_manager

    # 用于在流结束后保存对话的数据
    save_data = {
        "question": request.question,
        "answer": "",
        "thinking": "",
        "session_id": request.session_id,
        "use_conversation": request.use_conversation
    }

    async def generate():
        """生成器函数"""
        nonlocal save_data

        try:
            async for chunk in rag_engine.query_stream(
                question=request.question,
                use_conversation=request.use_conversation,
                session_id=request.session_id,
                deep_thinking=request.deep_thinking,
                web_search=request.web_search
            ):
                # 解析chunk以获取session_id和累积答案
                if chunk.startswith('data: '):
                    try:
                        data = json.loads(chunk[6:].strip())
                        if data.get('type') == 'meta':
                            save_data["session_id"] = data.get('session_id') or save_data["session_id"]
                        elif data.get('type') == 'thinking':
                            save_data["thinking"] += data.get('content', '')
                        elif data.get('type') == 'content':
                            save_data["answer"] += data.get('content', '')
                        elif data.get('type') == 'done':
                            # 在发送done之前，先保存对话
                            if save_data["use_conversation"] and save_data["session_id"] and save_data["answer"]:
                                # 如果有思考内容，将其包装在特殊标记中一起保存
                                full_answer = save_data["answer"]
                                if save_data["thinking"]:
                                    full_answer = f'<think>{save_data["thinking"]}</think>\n\n{save_data["answer"]}'
                                print(f"[API] 在done时保存对话: session_id={save_data['session_id']}, answer_len={len(full_answer)}, has_thinking={bool(save_data['thinking'])}")
                                try:
                                    await memory_manager.add_exchange(
                                        save_data["session_id"],
                                        save_data["question"],
                                        full_answer
                                    )
                                    print(f"[API] 对话保存成功")
                                except Exception as e:
                                    print(f"[API] 保存对话失败: {e}")
                        elif data.get('type') == 'error':
                            # 发生错误时，如果有部分答案也尝试保存
                            if save_data["use_conversation"] and save_data["session_id"]:
                                error_answer = save_data["answer"] if save_data["answer"] else f"[查询出错: {data.get('error', '未知错误')}]"
                                print(f"[API] 发生错误，尝试保存对话: session_id={save_data['session_id']}")
                                try:
                                    await memory_manager.add_exchange(
                                        save_data["session_id"],
                                        save_data["question"],
                                        error_answer
                                    )
                                    print(f"[API] 错误情况下对话保存成功")
                                except Exception as e:
                                    print(f"[API] 错误情况下保存对话失败: {e}")
                    except Exception as e:
                        print(f"[API] 解析chunk失败: {e}")
                yield chunk
        except Exception as e:
            # 捕获流式生成过程中的异常
            print(f"[API] 流式生成异常: {e}")
            error_data = {
                "type": "error",
                "error": str(e)
            }
            # 尝试保存对话（包含错误信息）
            if save_data["use_conversation"] and save_data["session_id"]:
                error_answer = save_data["answer"] if save_data["answer"] else f"[查询出错: {str(e)}]"
                try:
                    await memory_manager.add_exchange(
                        save_data["session_id"],
                        save_data["question"],
                        error_answer
                    )
                    print(f"[API] 异常情况下对话保存成功")
                except Exception as save_error:
                    print(f"[API] 异常情况下保存对话失败: {save_error}")
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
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


@router.get("/conversation/{session_id}", response_model=ConversationHistoryResponse)
async def get_conversation_history(session_id: str):
    """获取指定会话的对话历史"""
    try:
        history = rag_engine.get_conversation_history(session_id)

        conversation_history = []
        for msg in history:
            conversation_history.append(
                ConversationHistoryItem(
                    role=msg["type"],
                    content=msg["content"],
                    timestamp=msg["timestamp"],
                    metadata=msg.get("metadata", {})
                )
            )

        return ConversationHistoryResponse(
            session_id=session_id,
            messages=conversation_history,
            total_messages=len(conversation_history)
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取对话历史失败: {str(e)}"
        )


@router.delete("/conversation/{session_id}")
async def delete_conversation_session(session_id: str):
    """删除指定的对话会话"""
    try:
        rag_engine.clear_conversation_memory(session_id)
        return {
            "message": "对话已删除",
            "session_id": session_id
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除对话失败: {str(e)}"
        )


@router.delete("/conversation")
async def clear_conversation_history():
    """清空当前对话历史"""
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


@router.delete("/documents/file")
async def delete_document_by_path(path: str = Query(..., description="文档文件路径")):
    """按文件路径删除文档"""
    try:
        import os

        # 检查文件是否存在
        if not os.path.exists(path):
            raise HTTPException(
                status_code=404,
                detail=f"文件不存在: {path}"
            )

        # 从向量数据库中删除相关文档块
        # 搜索所有包含此文件路径的文档
        try:
            all_docs = vector_db.search_documents("", k=10000)
            doc_ids_to_delete = []
            for doc in all_docs:
                if doc.metadata.get("source") == path or doc.metadata.get("file_path") == path:
                    if "doc_id" in doc.metadata:
                        doc_ids_to_delete.append(doc.metadata["doc_id"])

            if doc_ids_to_delete:
                vector_db.delete_documents(doc_ids_to_delete)
        except Exception as e:
            print(f"从向量数据库删除文档块时出错: {e}")

        # 删除物理文件
        os.remove(path)

        return {
            "message": "文档删除成功",
            "path": path
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除文档失败: {str(e)}"
        )


@router.get("/documents/download")
async def download_document(path: str = Query(..., description="文档文件路径")):
    """下载文档"""
    import os
    import urllib.parse

    # 检查文件是否存在
    if not os.path.exists(path):
        raise HTTPException(
            status_code=404,
            detail=f"文件不存在: {path}"
        )

    # 获取文件名
    filename = os.path.basename(path)
    # URL编码文件名以支持中文
    encoded_filename = urllib.parse.quote(filename)

    return FileResponse(
        path=path,
        filename=filename,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
        }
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


# 记忆相关API端点

@router.post("/conversation/new", response_model=ConversationSessionResponse)
async def start_new_conversation(request: ConversationSessionRequest):
    """开始新的对话会话"""
    try:
        user_id = request.user_id or "default"
        title = request.title or f"对话_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        session_id = await rag_engine.start_new_conversation(
            user_id=user_id,
            title=title
        )

        # 获取会话信息
        sessions = rag_engine.get_recent_conversations(user_id, 1)
        if sessions:
            session_info = sessions[0]
            return ConversationSessionResponse(
                session_id=session_id,
                user_id=session_info["user_id"],
                title=session_info["title"],
                created_at=session_info["created_at"],
                updated_at=session_info["updated_at"],
                message_count=session_info["message_count"],
                metadata=session_info.get("metadata", {})
            )
        else:
            return ConversationSessionResponse(
                session_id=session_id,
                user_id=user_id,
                title=title,
                created_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat(),
                message_count=0,
                metadata={}
            )

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"创建新会话失败: {str(e)}"
        )


@router.get("/conversation")
async def get_recent_conversations(
    user_id: str = Query(default="default"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50)
):
    """获取最近的对话会话（分页）"""
    try:
        offset = (page - 1) * page_size
        sessions = rag_engine.get_recent_conversations(user_id, page_size, offset)
        total = rag_engine.get_conversations_count(user_id)
        total_pages = (total + page_size - 1) // page_size

        return {
            "sessions": [
                {
                    "session_id": session["session_id"],
                    "user_id": session["user_id"],
                    "title": session["title"],
                    "created_at": session["created_at"],
                    "updated_at": session["updated_at"],
                    "message_count": session["message_count"],
                    "metadata": session.get("metadata", {})
                }
                for session in sessions
            ],
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages
            }
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取对话会话失败: {str(e)}"
        )


@router.post("/conversation/{session_id}/summary", response_model=ConversationSummaryResponse)
async def generate_conversation_summary(session_id: str):
    """生成会话摘要"""
    try:
        summary = await rag_engine.generate_conversation_summary(session_id)

        return ConversationSummaryResponse(
            session_id=session_id,
            summary=summary,
            created_at=datetime.now().isoformat()
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"生成会话摘要失败: {str(e)}"
        )


@router.get("/knowledge/search", response_model=KnowledgeSearchResponse)
async def search_knowledge_points(query: str = Query(..., min_length=1), limit: int = Query(default=10, le=50)):
    """搜索历史知识点"""
    try:
        knowledge_points = await rag_engine.search_knowledge_points(query, limit)

        results = [
            KnowledgePointItem(
                knowledge_text=point["knowledge_text"],
                importance_score=point["importance_score"],
                created_at=point["created_at"],
                session_id=point["session_id"]
            )
            for point in knowledge_points
        ]

        return KnowledgeSearchResponse(
            query=query,
            results=results,
            total_found=len(results)
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"搜索知识点失败: {str(e)}"
        )