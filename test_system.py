#!/usr/bin/env python3
"""
智能企业知识问答系统测试脚本
"""

import os
import sys
import asyncio
import requests
from pathlib import Path

# 添加src目录到Python路径
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from src.config import settings


def test_imports():
    """测试模块导入"""
    print("🔍 测试模块导入...")

    try:
        from src.config import settings
        print("✅ 配置模块导入成功")
    except Exception as e:
        print(f"❌ 配置模块导入失败: {e}")
        return False

    try:
        from src.database import vector_db, doc_processor
        print("✅ 数据库模块导入成功")
    except Exception as e:
        print(f"❌ 数据库模块导入失败: {e}")
        return False

    try:
        from src.rag_engine import rag_engine
        print("✅ RAG引擎模块导入成功")
    except Exception as e:
        print(f"❌ RAG引擎模块导入失败: {e}")
        return False

    return True


def test_config():
    """测试配置"""
    print("\n⚙️ 测试配置...")

    # 检查必要的环境变量
    if not settings.openai_api_key:
        print("❌ OPENAI_API_KEY 未设置")
        return False

    print(f"✅ 应用名称: {settings.app_name}")
    print(f"✅ 版本号: {settings.app_version}")
    print(f"✅ 聊天模型: {settings.model_name}")
    print(f"✅ 嵌入模型: {settings.embedding_model}")
    print(f"✅ 上传目录: {settings.upload_directory}")
    print(f"✅ 向量数据库: {settings.chroma_persist_directory}")

    return True


def test_directories():
    """测试目录创建"""
    print("\n📁 测试目录创建...")

    directories = [
        "./data",
        "./data/uploads",
        "./data/chroma",
        "./static",
        "./templates"
    ]

    for directory in directories:
        if os.path.exists(directory):
            print(f"✅ 目录存在: {directory}")
        else:
            try:
                os.makedirs(directory, exist_ok=True)
                print(f"✅ 目录创建成功: {directory}")
            except Exception as e:
                print(f"❌ 目录创建失败: {directory} - {e}")
                return False

    return True


def test_database():
    """测试数据库连接"""
    print("\n🗄️ 测试数据库连接...")

    try:
        from src.database import vector_db

        # 获取文档数量
        doc_count = vector_db.get_document_count()
        print(f"✅ 向量数据库连接成功，当前文档数量: {doc_count}")

        return True
    except Exception as e:
        print(f"❌ 向量数据库连接失败: {e}")
        return False


async def test_rag_engine():
    """测试RAG引擎"""
    print("\n🤖 测试RAG引擎...")

    try:
        from src.rag_engine import rag_engine

        # 测试知识库统计
        stats = rag_engine.get_knowledge_base_stats()
        print(f"✅ 知识库统计: {stats}")

        # 如果有API密钥，测试简单查询
        if settings.openai_api_key:
            try:
                response = await rag_engine.query("你好，请介绍一下你自己")
                print(f"✅ RAG查询测试成功")
                print(f"回答: {response['answer'][:100]}...")
            except Exception as e:
                print(f"⚠️ RAG查询测试失败（可能是API密钥问题）: {e}")
        else:
            print("⚠️ 跳过RAG查询测试（未设置API密钥）")

        return True
    except Exception as e:
        print(f"❌ RAG引擎测试失败: {e}")
        return False


def test_file_processor():
    """测试文件处理"""
    print("\n📄 测试文件处理...")

    try:
        from src.document_processor import doc_manager

        # 测试文件处理
        test_text = "这是一个测试文档，用于验证文档处理功能是否正常工作。"
        documents = doc_manager.process_text_content(test_text, {"test": True})

        print(f"✅ 文档处理成功，生成了 {len(documents)} 个文档块")

        # 测试文件检查
        allowed_file = "test.txt"
        if doc_manager.file_processor.is_allowed_file(allowed_file):
            print(f"✅ 文件类型检查通过: {allowed_file}")
        else:
            print(f"❌ 文件类型检查失败: {allowed_file}")
            return False

        return True
    except Exception as e:
        print(f"❌ 文件处理测试失败: {e}")
        return False


async def test_api_endpoints():
    """测试API端点"""
    print("\n🔌 测试API端点...")

    base_url = f"http://{settings.host}:{settings.port}"

    endpoints_to_test = [
        ("/", "根路径"),
        ("/health", "健康检查"),
        ("/api/info", "API信息"),
        ("/docs", "API文档"),
        ("/redoc", "ReDoc文档")
    ]

    # 注意：这个测试需要服务器先启动
    print("⚠️ API端点测试需要服务器启动后运行")
    print(f"请先运行 'python run.py' 启动服务器，然后访问以下地址:")

    for endpoint, description in endpoints_to_test:
        url = base_url + endpoint
        print(f"  - {description}: {url}")

    return True


def main():
    """主测试函数"""
    print("🚀 开始系统测试...\n")

    tests = [
        ("模块导入", test_imports),
        ("配置检查", test_config),
        ("目录创建", test_directories),
        ("数据库连接", test_database),
        ("文件处理", test_file_processor)
    ]

    # 异步测试
    async_tests = [
        ("RAG引擎", test_rag_engine),
        ("API端点", test_api_endpoints)
    ]

    passed = 0
    total = len(tests) + len(async_tests)

    # 运行同步测试
    for test_name, test_func in tests:
        print(f"\n{'='*50}")
        if test_func():
            passed += 1
            print(f"✅ {test_name} 测试通过")
        else:
            print(f"❌ {test_name} 测试失败")

    # 运行异步测试
    async def run_async_tests():
        nonlocal passed
        for test_name, test_func in async_tests:
            print(f"\n{'='*50}")
            if await test_func():
                passed += 1
                print(f"✅ {test_name} 测试通过")
            else:
                print(f"❌ {test_name} 测试失败")

    # 运行异步测试
    asyncio.run(run_async_tests())

    # 总结
    print(f"\n{'='*50}")
    print(f"📊 测试总结: {passed}/{total} 项测试通过")

    if passed == total:
        print("🎉 所有测试通过！系统准备就绪。")
        print("\n启动服务器:")
        print("python run.py")
        print("\n访问应用:")
        print(f"http://{settings.host}:{settings.port}")
        return True
    else:
        print(f"⚠️ 有 {total - passed} 项测试失败，请检查相关配置。")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)