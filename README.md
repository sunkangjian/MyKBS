# MyKBS - 智能企业知识问答系统

基于大模型和 RAG（检索增强生成）技术的智能知识库问答系统，支持本地部署、多种模型接入、联网搜索等功能。

## 功能特性

- **RAG 知识库问答** - 上传文档构建知识库，基于语义检索回答问题
- **长期记忆** - 支持多轮对话，自动记忆历史上下文
- **深度思考** - 支持 DeepSeek-R1 等模型的深度推理能力
- **联网搜索** - 自动联网获取实时信息（支持 Bing、搜狗、DuckDuckGo）
- **智能路由** - 根据问题类型自动选择知识库检索或联网搜索
- **Query 改写** - 结合上下文优化检索查询，解决指代消解问题
- **Rerank 重排序** - 使用交叉编码器对检索结果进行精排
- **本地模型支持** - 支持本地部署 Embedding 和 Rerank 模型
- **多格式文档** - 支持 PDF、Word、Excel、Markdown、TXT 等格式
- **流式输出** - SSE 流式响应，实时展示生成内容

## 技术架构

```
┌─────────────────────────────────────────────────────────────┐
│                        前端 (Web UI)                         │
├─────────────────────────────────────────────────────────────┤
│                     FastAPI 后端服务                         │
├──────────┬──────────┬──────────┬──────────┬────────────────┤
│  智能路由 │ Query改写 │  RAG引擎  │ 联网搜索  │   对话记忆     │
├──────────┴──────────┴──────────┴──────────┴────────────────┤
│  Embedding │  Reranker  │  ChromaDB  │  LLM (DeepSeek/GPT) │
└─────────────────────────────────────────────────────────────┘
```

## 快速开始

### 环境要求

- Python 3.12+
- [uv](https://github.com/astral-sh/uv) (推荐) 或 pip
- 大模型服务（以下任选其一）：
  - [Ollama](https://ollama.ai/) 本地部署
  - OpenAI API
  - DeepSeek API
  - 其他 OpenAI 兼容 API

### 1. 克隆项目

```bash
git clone https://github.com/your-username/MyKBS.git
cd MyKBS
```

### 2. 安装依赖

**使用 uv（推荐）**
```bash
# 安装 uv
pip install uv

# 创建虚拟环境并安装依赖
uv sync
```

**使用 pip**
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .
```

### 3. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env` 文件，配置大模型服务：

**使用 Ollama（本地部署）**
```env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
MODEL_NAME=deepseek-r1:8b
```

**使用 OpenAI API**
```env
OPENAI_API_KEY=sk-your-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o
```

**使用 DeepSeek API**
```env
OPENAI_API_KEY=your-deepseek-api-key
OPENAI_BASE_URL=https://api.deepseek.com/v1
MODEL_NAME=deepseek-chat
```

### 4. 下载本地模型（可选）

如需使用本地 Embedding 和 Rerank 模型：

```bash
# 创建模型目录
mkdir -p data/models

# 下载 Embedding 模型
huggingface-cli download Qwen/Qwen3-Embedding-0.6B \
  --local-dir data/models/Qwen/Qwen3-Embedding-0.6B \
  --local-dir-use-symlinks False

# 下载 Rerank 模型
huggingface-cli download Qwen/Qwen3-Reranker-0.6B \
  --local-dir data/models/Qwen/Qwen3-Reranker-0.6B \
  --local-dir-use-symlinks False
```

然后在 `.env` 中配置：
```env
EMBEDDING_PROVIDER=huggingface
EMBEDDING_MODEL=./data/models/Qwen/Qwen3-Embedding-0.6B
RERANK_ENABLED=true
RERANK_MODEL=./data/models/Qwen/Qwen3-Reranker-0.6B
```

### 5. 启动服务

```bash
# 使用 uv
uv run python run.py

# 或直接运行
python run.py
```

服务启动后访问：
- Web UI: http://localhost:8000
- API 文档: http://localhost:8000/docs

## 配置说明

### 完整配置示例

```env
# 应用配置
APP_NAME=智能企业知识问答系统
DEBUG=True
HOST=0.0.0.0
PORT=8000

# 大模型配置
OPENAI_API_KEY=your-api-key
OPENAI_BASE_URL=http://localhost:11434/v1
MODEL_NAME=deepseek-r1:8b
MODEL_TEMPERATURE=0.1

# Embedding 配置
EMBEDDING_PROVIDER=huggingface          # huggingface 或 openai
EMBEDDING_MODEL=./data/models/Qwen/Qwen3-Embedding-0.6B
EMBEDDING_DEVICE=cpu                     # cpu, cuda, mps
EMBEDDING_NORMALIZE=true
# EMBEDDING_API_URL=                     # OpenAI 模式时配置
# EMBEDDING_API_KEY=

# 深度思考配置
ENABLE_DEEP_THINKING=true

# Rerank 配置
RERANK_ENABLED=true
RERANK_MODEL=./data/models/Qwen/Qwen3-Reranker-0.6B
RERANK_TOP_N=5                           # 重排后返回文档数
RERANK_INITIAL_K=20                      # 初始检索文档数
# RERANK_API_URL=                        # 使用 API 时配置
# RERANK_API_KEY=

# Query 改写配置
QUERY_REWRITE_ENABLED=true
QUERY_REWRITE_SUB_QUERIES=false
QUERY_REWRITE_MAX_SUB_QUERIES=3

# 智能路由配置
SMART_ROUTING_ENABLED=true
SMART_ROUTING_AUTO=true                  # 自动判断是否联网搜索
SMART_ROUTING_DEFAULT=knowledge_base

# 网络代理（联网搜索使用）
# HTTP_PROXY=http://127.0.0.1:7890
# HTTPS_PROXY=http://127.0.0.1:7890

# 向量数据库配置
CHROMA_PERSIST_DIRECTORY=./data/chroma
COLLECTION_NAME=knowledge_base

# 文档处理配置
UPLOAD_DIRECTORY=./data/uploads
MAX_FILE_SIZE_MB=50
CHUNK_SIZE=1000
CHUNK_OVERLAP=200

# 安全配置
SECRET_KEY=your-secret-key-change-in-production
```

### 功能开关

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `ENABLE_DEEP_THINKING` | 启用深度思考 | true |
| `RERANK_ENABLED` | 启用 Rerank 重排序 | true |
| `QUERY_REWRITE_ENABLED` | 启用 Query 改写 | true |
| `SMART_ROUTING_ENABLED` | 启用智能路由 | true |
| `SMART_ROUTING_AUTO` | 自动判断路由 | true |

## Docker 部署

### 构建镜像

```bash
docker build -t mykbs .
```

### 运行容器

```bash
docker run -d \
  --name mykbs \
  -p 8000:8000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/.env:/app/.env \
  mykbs
```

### Docker Compose

```yaml
version: '3.8'
services:
  mykbs:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./.env:/app/.env
    environment:
      - PYTHONUNBUFFERED=1
    restart: unless-stopped
```

## API 接口

### 问答查询

```bash
# 流式查询
curl -X POST "http://localhost:8000/api/v1/query/stream" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "你好",
    "use_conversation": true,
    "deep_thinking": false,
    "web_search": false
  }'
```

### 文档上传

```bash
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -F "file=@document.pdf"
```

### 知识库管理

```bash
# 获取统计信息
curl "http://localhost:8000/api/v1/knowledge-base/stats"

# 搜索文档
curl -X POST "http://localhost:8000/api/v1/documents/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "关键词", "k": 5}'
```

完整 API 文档请访问: http://localhost:8000/docs

## 项目结构

```
MyKBS/
├── src/
│   ├── api.py              # API 路由
│   ├── config.py           # 配置管理
│   ├── rag_engine.py       # RAG 核心引擎
│   ├── embeddings.py       # Embedding 模块
│   ├── reranker.py         # Rerank 模块
│   ├── query_rewriter.py   # Query 改写模块
│   ├── query_router.py     # 智能路由模块
│   ├── web_search.py       # 联网搜索模块
│   ├── conversation_memory.py  # 对话记忆
│   ├── document_processor.py   # 文档处理
│   ├── database.py         # 向量数据库
│   └── models.py           # 数据模型
├── templates/
│   └── index.html          # Web UI
├── static/
│   ├── css/
│   └── js/
├── data/
│   ├── uploads/            # 上传文档
│   ├── chroma/             # 向量数据库
│   └── models/             # 本地模型
├── run.py                  # 启动脚本
├── pyproject.toml          # 项目配置
├── Dockerfile
├── .env.example
└── README.md
```

## 常见问题

### 1. Embedding 模型下载慢

使用国内镜像：
```bash
export HF_ENDPOINT=https://hf-mirror.com
huggingface-cli download Qwen/Qwen3-Embedding-0.6B ...
```

### 2. CUDA 内存不足

切换到 CPU 模式：
```env
EMBEDDING_DEVICE=cpu
```

或使用更小的模型。

### 3. 联网搜索失败

检查网络连接，或配置代理：
```env
HTTP_PROXY=http://127.0.0.1:7890
HTTPS_PROXY=http://127.0.0.1:7890
```

### 4. Reranker padding token 错误

已在代码中修复。如仍遇到问题，确保使用最新版本的 `sentence-transformers`。

## 技术栈

- **后端框架**: FastAPI
- **大模型**: LangChain + DeepSeek/OpenAI
- **向量数据库**: ChromaDB
- **Embedding**: HuggingFace Transformers / OpenAI
- **Rerank**: Sentence-Transformers CrossEncoder
- **前端**: 原生 HTML/CSS/JavaScript

## 许可证

MIT License

## 致谢

- [LangChain](https://github.com/langchain-ai/langchain)
- [ChromaDB](https://github.com/chroma-core/chroma)
- [Sentence-Transformers](https://github.com/UKPLab/sentence-transformers)
- [FastAPI](https://github.com/tiangolo/fastapi)
- [Qwen](https://github.com/QwenLM/Qwen) - Embedding & Reranker 模型
