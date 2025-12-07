#!/usr/bin/env python3
"""
智能企业知识问答系统启动脚本
"""

import os
import sys
import argparse
import uvicorn
from pathlib import Path

os.environ['CUDA_LAUNCH_BLOCKING'] = '1'

# 添加src目录到Python路径
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from src.config import settings
from src.embeddings import is_local_model_path


def get_model_source_tag(model_path: str) -> str:
    """获取模型来源标签"""
    if is_local_model_path(model_path):
        return "本地"
    return "远程"


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="智能企业知识问答系统")
    parser.add_argument(
        "--host",
        default=settings.host,
        help=f"绑定地址 (默认: {settings.host})"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=settings.port,
        help=f"绑定端口 (默认: {settings.port})"
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        default=settings.debug,
        help="启用自动重载 (开发模式)"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="工作进程数 (生产模式)"
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="环境配置文件路径"
    )

    args = parser.parse_args()

    # 检查环境配置文件
    if os.path.exists(args.env_file):
        print(f"[OK] 使用环境配置文件: {args.env_file}")
    else:
        print(f"[WARNING] 环境配置文件不存在: {args.env_file}")
        print(f"请复制 .env.example 为 .env 并配置相关参数")

    # 检查必要的环境变量
    required_env_vars = ["OPENAI_API_KEY"]
    missing_vars = []

    for var in required_env_vars:
        if not os.getenv(var) and not getattr(settings, var.lower(), None):
            missing_vars.append(var)

    if missing_vars:
        print(f"[ERROR] 缺少必要的环境变量: {', '.join(missing_vars)}")
        print("请在 .env 文件中配置这些变量")
        sys.exit(1)

    # 确保必要的目录存在
    os.makedirs("./data", exist_ok=True)
    os.makedirs("./data/uploads", exist_ok=True)
    os.makedirs("./data/chroma", exist_ok=True)
    os.makedirs("./static", exist_ok=True)
    os.makedirs("./templates", exist_ok=True)

    # 启动信息
    print(f"\n{'='*60}")
    print(f"  {settings.app_name} v{settings.app_version}")
    print(f"{'='*60}")

    # 服务配置
    print(f"\n[服务配置]")
    print(f"  地址: http://{args.host}:{args.port}")
    print(f"  API文档: http://{args.host}:{args.port}/docs")
    print(f"  自动重载: {'启用' if args.reload else '禁用'}")
    print(f"  工作进程: {args.workers}")

    # 模型配置
    print(f"\n[模型配置]")
    print(f"  LLM: {settings.model_name}")
    print(f"  LLM API: {settings.openai_base_url}")
    print(f"  Temperature: {settings.model_temperature}")
    print(f"  深度思考: {'启用' if settings.enable_deep_thinking else '禁用'}")

    # Embedding 配置
    emb_source = get_model_source_tag(settings.embedding_model)
    print(f"\n[Embedding 配置]")
    print(f"  Provider: {settings.embedding_provider}")
    print(f"  Model: {settings.embedding_model} ({emb_source})")
    print(f"  Device: {settings.embedding_device}")
    if settings.embedding_api_url:
        print(f"  API URL: {settings.embedding_api_url}")

    # Rerank 配置
    print(f"\n[Rerank 配置]")
    print(f"  启用: {'是' if settings.rerank_enabled else '否'}")
    if settings.rerank_enabled:
        rerank_source = get_model_source_tag(settings.rerank_model)
        print(f"  Model: {settings.rerank_model} ({rerank_source})")
        print(f"  初始检索: {settings.rerank_initial_k} 条")
        print(f"  重排后: {settings.rerank_top_n} 条")
        if settings.rerank_api_url:
            print(f"  API URL: {settings.rerank_api_url}")

    # Query 改写配置
    print(f"\n[Query 改写]")
    print(f"  启用: {'是' if settings.query_rewrite_enabled else '否'}")
    if settings.query_rewrite_enabled:
        print(f"  子查询: {'是' if settings.query_rewrite_sub_queries else '否'}")

    # 智能路由配置
    print(f"\n[智能路由]")
    print(f"  启用: {'是' if settings.smart_routing_enabled else '否'}")
    if settings.smart_routing_enabled:
        print(f"  自动路由: {'是' if settings.smart_routing_auto else '否'}")
        print(f"  默认模式: {settings.smart_routing_default}")

    # 存储配置
    print(f"\n[存储配置]")
    print(f"  上传目录: {settings.upload_directory}")
    print(f"  向量数据库: {settings.chroma_persist_directory}")
    print(f"  Collection: {settings.collection_name}")

    # 文档处理配置
    print(f"\n[文档处理]")
    print(f"  Chunk Size: {settings.chunk_size}")
    print(f"  Chunk Overlap: {settings.chunk_overlap}")
    print(f"  最大文件: {settings.max_file_size_mb} MB")

    print(f"\n{'='*60}")
    print(f"  服务启动中...")
    print(f"{'='*60}\n")

    # 启动服务器
    try:
        uvicorn.run(
            "src.main:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
            workers=args.workers if not args.reload else 1,
            log_level="info" if not settings.debug else "debug",
            access_log=True
        )
    except KeyboardInterrupt:
        print(f"\n[STOPPED] {settings.app_name} 已停止")
    except Exception as e:
        print(f"\n[ERROR] 启动失败: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()