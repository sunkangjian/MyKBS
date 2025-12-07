from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from datetime import datetime


class QueryRequest(BaseModel):
    """查询请求模型"""
    question: str = Field(..., description="用户问题", min_length=1, max_length=1000)
    use_conversation: bool = Field(default=False, description="是否使用对话模式")
    session_id: Optional[str] = Field(default=None, description="会话ID")
    k: int = Field(default=5, description="返回的文档数量", ge=1, le=20)
    deep_thinking: bool = Field(default=False, description="是否使用深度思考模式")
    web_search: bool = Field(default=False, description="是否启用联网搜索")


class QueryResponse(BaseModel):
    """查询响应模型"""
    answer: str = Field(..., description="AI回答")
    sources: List[Dict[str, Any]] = Field(default=[], description="相关来源")
    question: str = Field(..., description="原始问题")
    response_time_ms: float = Field(..., description="响应时间（毫秒）")
    timestamp: str = Field(..., description="查询时间戳")
    use_conversation: bool = Field(..., description="是否使用对话模式")
    session_id: Optional[str] = Field(default=None, description="会话ID")
    memory_context: Optional[str] = Field(default=None, description="使用的记忆上下文")
    error: Optional[bool] = Field(default=False, description="是否出错")


class DocumentUploadResponse(BaseModel):
    """文档上传响应模型"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="响应消息")
    doc_ids: List[str] = Field(default=[], description="添加的文档ID列表")
    file_info: Optional[Dict[str, Any]] = Field(default=None, description="文件信息")


class DocumentInfo(BaseModel):
    """文档信息模型"""
    name: str = Field(..., description="文件名")
    path: str = Field(..., description="文件路径")
    size: int = Field(..., description="文件大小（字节）")
    extension: str = Field(..., description="文件扩展名")
    hash: str = Field(..., description="文件MD5哈希")
    created_time: Optional[float] = Field(default=None, description="创建时间")
    modified_time: Optional[float] = Field(default=None, description="修改时间")


class SearchRequest(BaseModel):
    """搜索请求模型"""
    query: str = Field(..., description="搜索查询", min_length=1, max_length=500)
    k: int = Field(default=5, description="返回结果数量", ge=1, le=50)
    include_scores: bool = Field(default=False, description="是否包含相似度分数")
    filter_dict: Optional[Dict[str, Any]] = Field(default=None, description="过滤条件")


class SearchResult(BaseModel):
    """搜索结果模型"""
    content: str = Field(..., description="文档内容")
    metadata: Dict[str, Any] = Field(..., description="文档元数据")
    similarity_score: Optional[float] = Field(default=None, description="相似度分数")


class SearchResponse(BaseModel):
    """搜索响应模型"""
    results: List[SearchResult] = Field(..., description="搜索结果列表")
    query: str = Field(..., description="原始查询")
    total_found: int = Field(..., description="找到的结果总数")
    response_time_ms: float = Field(..., description="响应时间（毫秒）")


class ConversationHistory(BaseModel):
    """对话历史模型"""
    role: str = Field(..., description="角色：user或assistant")
    content: str = Field(..., description="对话内容")
    timestamp: Optional[datetime] = Field(default=None, description="时间戳")


class ConversationResponse(BaseModel):
    """对话响应模型"""
    history: List[ConversationHistory] = Field(..., description="对话历史")
    total_messages: int = Field(..., description="消息总数")


class KnowledgeBaseStats(BaseModel):
    """知识库统计信息模型"""
    total_documents: int = Field(..., description="文档总数")
    embedding_model: str = Field(..., description="嵌入模型")
    chat_model: str = Field(..., description="聊天模型")
    last_updated: str = Field(..., description="最后更新时间")


class SystemConfigUpdate(BaseModel):
    """系统配置更新模型"""
    system_prompt: Optional[str] = Field(default=None, description="系统提示词")
    chunk_size: Optional[int] = Field(default=None, description="文档分块大小", ge=100, le=10000)
    chunk_overlap: Optional[int] = Field(default=None, description="分块重叠大小", ge=0, le=1000)
    similarity_threshold: Optional[float] = Field(default=None, description="相似度阈值", ge=0.0, le=1.0)


class HealthCheckResponse(BaseModel):
    """健康检查响应模型"""
    status: str = Field(..., description="服务状态")
    service: str = Field(..., description="服务名称")
    version: str = Field(..., description="版本号")
    uptime: Optional[str] = Field(default=None, description="运行时间")
    database_status: Optional[str] = Field(default=None, description="数据库状态")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    error: str = Field(..., description="错误类型")
    message: str = Field(..., description="错误消息")
    details: Optional[Dict[str, Any]] = Field(default=None, description="错误详情")
    timestamp: str = Field(..., description="错误时间戳")


class BatchDocumentRequest(BaseModel):
    """批量文档处理请求"""
    texts: List[str] = Field(..., description="文本内容列表", min_items=1, max_items=100)
    metadata_list: Optional[List[Dict[str, Any]]] = Field(default=None, description="元数据列表")
    category: Optional[str] = Field(default=None, description="文档分类")


class BatchDocumentResponse(BaseModel):
    """批量文档处理响应"""
    success_count: int = Field(..., description="成功处理的文档数量")
    failed_count: int = Field(..., description="处理失败的文档数量")
    doc_ids: List[str] = Field(..., description="成功添加的文档ID列表")
    errors: List[str] = Field(default=[], description="错误信息列表")


class FeedbackRequest(BaseModel):
    """反馈请求模型"""
    question: str = Field(..., description="原始问题")
    answer: str = Field(..., description="AI回答")
    rating: int = Field(..., description="评分（1-5）", ge=1, le=5)
    feedback_text: Optional[str] = Field(default=None, description="反馈文本")
    improvement_suggestions: Optional[str] = Field(default=None, description="改进建议")


class DocumentDeleteRequest(BaseModel):
    """文档删除请求"""
    doc_ids: List[str] = Field(..., description="要删除的文档ID列表", min_items=1)
    confirm: bool = Field(default=False, description="确认删除")


class DocumentUpdateRequest(BaseModel):
    """文档更新请求"""
    doc_id: str = Field(..., description="文档ID")
    content: str = Field(..., description="新内容", min_length=1)
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="更新的元数据")


# 记忆相关数据模型

class ConversationSessionRequest(BaseModel):
    """对话会话请求"""
    user_id: Optional[str] = Field(default="default", description="用户ID")
    title: Optional[str] = Field(default=None, description="对话标题")


class ConversationSessionResponse(BaseModel):
    """对话会话响应"""
    session_id: str = Field(..., description="会话ID")
    user_id: str = Field(..., description="用户ID")
    title: str = Field(..., description="对话标题")
    created_at: str = Field(..., description="创建时间")
    updated_at: str = Field(..., description="更新时间")
    message_count: int = Field(..., description="消息数量")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="元数据")


class ConversationHistoryItem(BaseModel):
    """对话历史项"""
    role: str = Field(..., description="角色：human或ai")
    content: str = Field(..., description="消息内容")
    timestamp: str = Field(..., description="时间戳")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="元数据")


class ConversationHistoryResponse(BaseModel):
    """对话历史响应"""
    session_id: str = Field(..., description="会话ID")
    messages: List[ConversationHistoryItem] = Field(..., description="消息列表")
    total_messages: int = Field(..., description="总消息数")


class ConversationSummaryRequest(BaseModel):
    """对话摘要请求"""
    session_id: str = Field(..., description="会话ID")


class ConversationSummaryResponse(BaseModel):
    """对话摘要响应"""
    session_id: str = Field(..., description="会话ID")
    summary: str = Field(..., description="摘要内容")
    created_at: str = Field(..., description="生成时间")


class KnowledgePointItem(BaseModel):
    """知识点项"""
    knowledge_text: str = Field(..., description="知识点内容")
    importance_score: float = Field(..., description="重要性评分")
    created_at: str = Field(..., description="创建时间")
    session_id: str = Field(..., description="来源会话ID")


class KnowledgeSearchResponse(BaseModel):
    """知识点搜索响应"""
    query: str = Field(..., description="搜索查询")
    results: List[KnowledgePointItem] = Field(..., description="搜索结果")
    total_found: int = Field(..., description="找到的总数")


class ConversationClearRequest(BaseModel):
    """对话清空请求"""
    session_id: Optional[str] = Field(default=None, description="会话ID，为空则清空当前会话")
    confirm: bool = Field(default=False, description="确认清空")