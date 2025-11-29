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
    print(f"\n[STARTUP] 启动 {settings.app_name} v{settings.app_version}")
    print(f"[INFO] 嵌入模型: {settings.embedding_model}")
    print(f"[INFO] 聊天模型: {settings.model_name}")
    print(f"[INFO] 服务地址: http://{args.host}:{args.port}")
    print(f"[INFO] API文档: http://{args.host}:{args.port}/docs")
    print(f"[INFO] ReDoc文档: http://{args.host}:{args.port}/redoc")
    print(f"[INFO] 上传目录: {settings.upload_directory}")
    print(f"[INFO] 向量数据库: {settings.chroma_persist_directory}")
    print(f"[INFO] 自动重载: {'启用' if args.reload else '禁用'}")
    print(f"[INFO] 工作进程: {args.workers}\n")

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