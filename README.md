# 智能企业知识问答系统

基于大模型和RAG（检索增强生成）技术的智能企业知识问答系统，提供完整的知识库管理、文档上传、智能问答等功能。

## ✨ 功能特性

### 🔍 智能问答
- 基于大模型的自然语言问答
- 支持对话记忆的连续问答
- 基于知识库的准确回答
- 实时响应和性能监控

### 📚 知识库管理
- 支持多种文档格式（PDF、Word、Excel、TXT、Markdown、HTML）
- 文档自动分块和向量化
- 批量文档处理
- 文档分类和元数据管理

### 🔎 知识搜索
- 基于向量相似度的语义搜索
- 支持相似度评分显示
- 灵活的搜索过滤条件
- 搜索结果高亮显示

### 🎨 用户界面
- 现代化的Web界面
- 响应式设计，支持移动端
- 实时聊天界面
- 拖拽上传文档

### ⚙️ 系统管理
- 完整的API接口
- 系统配置管理
- 健康检查和监控
- 用户反馈收集

## 🚀 快速开始

### 环境要求

- Python 3.12+
- OpenAI API密钥
- 足够的磁盘空间用于向量数据库

### 安装步骤

1. **克隆项目**
   ```bash
   git clone <repository-url>
   cd MyKBS2
   ```

2. **安装依赖**
   ```bash
   pip install -e .
   ```

3. **配置环境变量**
   ```bash
   # 复制环境配置文件
   cp .env.example .env

   # 编辑配置文件，设置必要的变量
   nano .env
   ```

4. **启动应用**
   ```bash
   python run.py
   ```

5. **访问应用**
   - 主界面: http://localhost:8000
   - API文档: http://localhost:8000/docs
   - ReDoc文档: http://localhost:8000/redoc

## 📁 项目结构

```
MyKBS2/
├── src/                    # 源代码目录
│   ├── main.py            # 主应用入口
│   ├── config.py          # 配置管理
│   ├── api.py             # API路由
│   ├── models.py          # 数据模型
│   ├── database.py        # 向量数据库
│   ├── rag_engine.py      # RAG问答引擎
│   └── document_processor.py  # 文档处理
├── static/                # 静态文件
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
├── templates/             # HTML模板
│   └── index.html
├── data/                  # 数据目录
│   ├── uploads/          # 上传的文档
│   └── chroma/           # 向量数据库
├── run.py                # 启动脚本
├── pyproject.toml        # 项目配置
├── .env.example          # 环境变量示例
└── README.md             # 项目说明
```

## ⚙️ 配置说明

### 环境变量

在 `.env` 文件中配置以下变量：

```bash
# 应用配置
APP_NAME=智能企业知识问答系统
DEBUG=True
HOST=0.0.0.0
PORT=8000

# 大模型配置
OPENAI_API_KEY=your-openai-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-3.5-turbo
EMBEDDING_MODEL=text-embedding-3-small

# 向量数据库配置
CHROMA_PERSIST_DIRECTORY=./data/chroma
COLLECTION_NAME=knowledge_base

# 文档处理配置
UPLOAD_DIRECTORY=./data/uploads
MAX_FILE_SIZE_MB=50
CHUNK_SIZE=1000
CHUNK_OVERLAP=200

# 安全配置
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### 系统配置

可以通过Web界面的"系统设置"页面调整：

- **系统提示词**: 自定义AI助手的回答风格和规则
- **文档分块大小**: 控制文档分割的粒度
- **分块重叠大小**: 控制文档块的上下文重叠

## 🔌 API接口

### 核心接口

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | `/api/v1/query` | 智能问答 |
| POST | `/api/v1/upload` | 上传文档 |
| POST | `/api/v1/search` | 搜索文档 |
| GET | `/api/v1/conversation` | 获取对话历史 |
| GET | `/api/v1/stats` | 获取知识库统计 |
| GET | `/health` | 健康检查 |

### API使用示例

#### 问答接口

```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "什么是人工智能？",
    "use_conversation": false,
    "k": 5
  }'
```

#### 文档上传接口

```bash
curl -X POST "http://localhost:8000/api/v1/upload" \
  -F "file=@document.pdf" \
  -F "category=technical"
```

## 📚 支持的文档格式

| 格式 | 扩展名 | 说明 |
|------|--------|------|
| 文本文件 | .txt | 纯文本文档 |
| Markdown | .md, .markdown | Markdown格式文档 |
| PDF文档 | .pdf | PDF格式文档 |
| Word文档 | .docx, .doc | Microsoft Word文档 |
| Excel表格 | .xlsx, .xls | Microsoft Excel表格 |
| 网页 | .html, .htm | HTML格式网页 |

## 🎯 使用场景

### 企业知识管理
- 企业内部文档检索
- 员工培训材料管理
- 业务流程问答
- 政策法规查询

### 技术文档支持
- API文档查询
- 技术问题解答
- 代码示例检索
- 开发指南查询

### 客户服务支持
- 常见问题解答
- 产品使用指南
- 故障排查帮助
- 售后支持文档

## 🔧 开发指南

### 启动开发环境

```bash
# 安装开发依赖
pip install -e ".[dev]"

# 启动开发服务器
python run.py --reload --host 0.0.0.0 --port 8000
```

### 代码格式化

```bash
# 使用black格式化代码
black src/

# 使用flake8检查代码质量
flake8 src/

# 使用mypy进行类型检查
mypy src/
```

### 运行测试

```bash
# 运行单元测试
pytest

# 运行测试并生成覆盖率报告
pytest --cov=src --cov-report=html
```

## 🚀 部署指南

### Docker部署

1. **构建Docker镜像**
   ```bash
   docker build -t mykbs:latest .
   ```

2. **运行容器**
   ```bash
   docker run -d \
     --name mykbs \
     -p 8000:8000 \
     -v $(pwd)/data:/app/data \
     -e OPENAI_API_KEY=your-api-key \
     mykbs:latest
   ```

### 生产环境部署

1. **使用Gunicorn**
   ```bash
   pip install gunicorn
   gunicorn -w 4 -k uvicorn.workers.UvicornWorker src.main:app
   ```

2. **使用Nginx反向代理**
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;

       location / {
           proxy_pass http://127.0.0.1:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       }
   }
   ```

## 🐛 故障排除

### 常见问题

1. **无法连接OpenAI API**
   - 检查API密钥是否正确
   - 确认网络连接正常
   - 验证API配额是否充足

2. **文档上传失败**
   - 检查文件格式是否支持
   - 确认文件大小是否超限
   - 查看服务器日志获取详细错误信息

3. **向量数据库错误**
   - 检查磁盘空间是否充足
   - 确认数据库目录权限正确
   - 考虑重置数据库

4. **搜索结果不准确**
   - 调整文档分块大小
   - 优化查询关键词
   - 检查文档质量和相关性

### 日志查看

```bash
# 查看应用日志
tail -f logs/app.log

# 查看错误日志
tail -f logs/error.log

# 查看访问日志
tail -f logs/access.log
```

## 🤝 贡献指南

1. Fork本项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建Pull Request

## 📄 许可证

本项目采用MIT许可证。详情请参阅 [LICENSE](LICENSE) 文件。

## 🙏 致谢

- [FastAPI](https://fastapi.tiangolo.com/) - 现代化的Python Web框架
- [LangChain](https://python.langchain.com/) - 大语言应用开发框架
- [ChromaDB](https://www.trychroma.com/) - 开源向量数据库
- [Bootstrap](https://getbootstrap.com/) - 前端UI框架

## 📞 联系我们

- 项目主页: [GitHub Repository](https://github.com/your-repo/MyKBS2)
- 问题反馈: [Issues](https://github.com/your-repo/MyKBS2/issues)
- 邮箱: your-email@example.com

---

**智能企业知识问答系统** - 让知识管理更智能，让信息获取更高效！