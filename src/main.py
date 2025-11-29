from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os
from pathlib import Path

from .config import settings
from .api import router as api_router
from .database import vector_db, doc_processor
from .rag_engine import rag_engine

# 创建FastAPI应用
app = FastAPI(
    title=settings.app_name,
    description="基于大模型和RAG技术的智能企业知识问答系统，提供完整的知识库管理、文档上传、智能问答等功能",
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=settings.allowed_methods,
    allow_headers=settings.allowed_headers,
)

# 创建静态文件目录
static_dir = Path("static")
static_dir.mkdir(exist_ok=True)

# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 创建模板目录
templates_dir = Path("templates")
templates_dir.mkdir(exist_ok=True)

# 模板配置
templates = Jinja2Templates(directory="templates")

# 注册API路由
app.include_router(api_router, prefix="/api/v1", tags=["API"])

# Web UI 主页
@app.get("/", response_class=HTMLResponse)
async def web_ui(request: Request):
    """返回Web UI主页"""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "app_name": settings.app_name
    })

# API信息端点 - 保留原有的根路径API信息
@app.get("/api")
async def api_info():
    """API信息"""
    return {
        "message": f"欢迎使用{settings.app_name} v{settings.app_version}",
        "docs": "/docs",
        "redoc": "/redoc",
        "api_base": "/api/v1"
    }

# 系统健康检查
@app.get("/health")
async def health_check():
    try:
        doc_count = vector_db.get_document_count()
        return {
            "status": "healthy",
            "service": settings.app_name,
            "version": settings.app_version,
            "database_status": "connected",
            "documents_count": doc_count
        }
    except Exception as e:
        return {
            "status": "error",
            "service": settings.app_name,
            "version": settings.app_version,
            "error": str(e)
        }

@app.get("/api/info")
async def api_info():
    """获取API信息"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "基于大模型和RAG技术的智能企业知识问答系统",
        "features": [
            "文档上传和管理",
            "智能问答",
            "对话记忆",
            "相似度搜索",
            "批量文档处理",
            "用户反馈",
            "系统配置"
        ],
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "api_base": "/api/v1",
            "query": "/api/v1/query",
            "upload": "/api/v1/upload",
            "search": "/api/v1/search",
            "conversation": "/api/v1/conversation",
            "stats": "/api/v1/stats",
            "documents": "/api/v1/documents"
        }
    }

# 启动事件
@app.on_event("startup")
async def startup_event():
    """应用启动时的初始化操作"""
    try:
        # 确保必要的目录存在
        os.makedirs("./data", exist_ok=True)
        os.makedirs("./data/uploads", exist_ok=True)
        os.makedirs("./data/chroma", exist_ok=True)
        os.makedirs("./static", exist_ok=True)
        os.makedirs("./templates", exist_ok=True)

        # 初始化向量数据库
        doc_count = vector_db.get_document_count()
        print(f"[OK] 向量数据库已初始化，当前文档数量: {doc_count}")

        # 打印配置信息
        print(f"[STARTUP] {settings.app_name} v{settings.app_version} 启动成功!")
        print(f"[INFO] 嵌入模型: {settings.embedding_model}")
        print(f"[INFO] 聊天模型: {settings.model_name}")
        print(f"[INFO] 上传目录: {settings.upload_directory}")
        print(f"[INFO] 向量数据库: {settings.chroma_persist_directory}")

    except Exception as e:
        print(f"[ERROR] 启动时发生错误: {str(e)}")

# 关闭事件
@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时的清理操作"""
    try:
        print(f"[SHUTDOWN] {settings.app_name} 正在关闭...")
        # 这里可以添加清理逻辑
        print("[OK] 应用已安全关闭")
    except Exception as e:
        print(f"[ERROR] 关闭时发生错误: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level="info"
    )
