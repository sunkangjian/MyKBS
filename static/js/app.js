// 全局变量
let conversationMode = false;
let conversationHistory = [];
let currentDocIds = [];

// API基础URL
const API_BASE = '/api/v1';

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});

// 初始化应用
function initializeApp() {
    // 绑定导航事件
    bindNavigationEvents();

    // 绑定上传事件
    bindUploadEvents();

    // 加载系统信息
    loadSystemInfo();

    // 加载知识库统计
    refreshStats();

    // 加载文档列表
    refreshDocuments();

    // 检查系统健康状态
    checkSystemHealth();
}

// 绑定导航事件
function bindNavigationEvents() {
    // 导航链接点击事件
    document.querySelectorAll('.nav-link').forEach(link => {
        link.addEventListener('click', function(e) {
            if (this.getAttribute('href').startsWith('#')) {
                e.preventDefault();
                const targetSection = this.getAttribute('href').substring(1);
                showSection(targetSection);

                // 更新导航状态
                document.querySelectorAll('.nav-link').forEach(navLink => {
                    navLink.classList.remove('active');
                });
                this.classList.add('active');
            }
        });
    });
}

// 显示指定内容区域
function showSection(sectionId) {
    // 隐藏所有内容区域
    document.querySelectorAll('.content-section').forEach(section => {
        section.style.display = 'none';
        section.classList.remove('active');
    });

    // 显示目标区域
    const targetSection = document.getElementById(sectionId);
    if (targetSection) {
        targetSection.style.display = 'block';
        setTimeout(() => {
            targetSection.classList.add('active');
        }, 10);
    }
}

// 绑定上传事件
function bindUploadEvents() {
    const uploadArea = document.getElementById('upload-area');
    const fileInput = document.getElementById('file-input');

    if (uploadArea && fileInput) {
        // 点击上传区域
        uploadArea.addEventListener('click', () => {
            fileInput.click();
        });

        // 文件选择
        fileInput.addEventListener('change', (e) => {
            handleFileUpload(e.target.files);
        });

        // 拖拽上传
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('dragover');
        });

        uploadArea.addEventListener('dragleave', () => {
            uploadArea.classList.remove('dragover');
        });

        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
            handleFileUpload(e.dataTransfer.files);
        });
    }
}

// 处理文件上传
async function handleFileUpload(files) {
    if (files.length === 0) return;

    const category = document.getElementById('document-category').value;
    const progressBar = document.getElementById('upload-progress');
    const progress = progressBar.querySelector('.progress-bar');
    const status = document.getElementById('upload-status');

    try {
        progressBar.style.display = 'block';
        let uploadedCount = 0;

        for (let i = 0; i < files.length; i++) {
            const file = files[i];

            // 更新状态
            status.textContent = `上传中... (${i + 1}/${files.length}) ${file.name}`;

            // 准备表单数据
            const formData = new FormData();
            formData.append('file', file);
            formData.append('category', category);

            // 上传文件
            const response = await fetch(`${API_BASE}/upload`, {
                method: 'POST',
                body: formData
            });

            if (response.ok) {
                const result = await response.json();
                uploadedCount++;
                currentDocIds.push(...result.doc_ids);
            } else {
                console.error(`上传文件失败: ${file.name}`);
            }

            // 更新进度条
            const progressPercent = ((i + 1) / files.length) * 100;
            progress.style.width = `${progressPercent}%`;
        }

        // 完成上传
        status.textContent = `完成! 成功上传 ${uploadedCount} 个文件`;

        // 刷新文档列表
        setTimeout(() => {
            refreshDocuments();
            refreshStats();
            progressBar.style.display = 'none';
            progress.style.width = '0%';
        }, 2000);

    } catch (error) {
        console.error('上传文件时出错:', error);
        status.textContent = '上传失败，请重试';
        progressBar.style.display = 'none';
        progress.style.width = '0%';
    }
}

// 批量上传文本
async function batchUploadTexts() {
    const textArea = document.getElementById('batch-text-upload');
    const category = document.getElementById('document-category').value;
    const texts = textArea.value.trim().split('\n').filter(text => text.trim());

    if (texts.length === 0) {
        alert('请输入要上传的文本内容');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/batch-upload`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                texts: texts,
                category: category
            })
        });

        if (response.ok) {
            const result = await response.json();
            alert(`成功上传 ${result.success_count} 个文档，失败 ${result.failed_count} 个`);
            textArea.value = '';
            refreshDocuments();
            refreshStats();
        } else {
            throw new Error('上传失败');
        }
    } catch (error) {
        console.error('批量上传失败:', error);
        alert('批量上传失败，请重试');
    }
}

// 提问
async function askQuestion() {
    const input = document.getElementById('question-input');
    const question = input.value.trim();

    if (!question) return;

    // 清空输入框
    input.value = '';

    // 添加用户消息到聊天界面
    addMessage('user', question);

    // 显示AI正在回复
    const loadingId = addMessage('assistant', '', true);

    try {
        const response = await fetch(`${API_BASE}/query`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                question: question,
                use_conversation: conversationMode,
                k: 5
            })
        });

        if (response.ok) {
            const result = await response.json();

            // 移除加载消息
            removeMessage(loadingId);

            // 添加AI回复
            addMessage('assistant', result.answer, false, result.sources);

            // 更新状态
            updateQueryStatus(`响应时间: ${result.response_time_ms}ms`);

            // 显示来源
            if (result.sources && result.sources.length > 0) {
                showSources(result.sources);
            }

        } else {
            throw new Error('查询失败');
        }
    } catch (error) {
        console.error('查询失败:', error);
        removeMessage(loadingId);
        addMessage('assistant', '抱歉，查询时出现错误，请重试。');
        updateQueryStatus('查询失败', true);
    }
}

// 添加消息到聊天界面
function addMessage(role, content, isLoading = false, sources = []) {
    const messagesContainer = document.getElementById('chat-messages');
    const messageId = 'msg-' + Date.now();

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;
    messageDiv.id = messageId;

    let avatar = '';
    if (role === 'user') {
        avatar = '<i class="fas fa-user"></i>';
    } else {
        avatar = '<i class="fas fa-robot"></i>';
    }

    let contentHtml = '';
    if (isLoading) {
        contentHtml = `
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        `;
    } else {
        contentHtml = `<div class="message-text">${content}</div>`;
    }

    messageDiv.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">
            ${contentHtml}
            <div class="message-time">${new Date().toLocaleTimeString()}</div>
        </div>
    `;

    messagesContainer.appendChild(messageDiv);

    // 滚动到底部
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    return messageId;
}

// 移除消息
function removeMessage(messageId) {
    const message = document.getElementById(messageId);
    if (message) {
        message.remove();
    }
}

// 显示来源
function showSources(sources) {
    const messagesContainer = document.getElementById('chat-messages');
    const sourcesDiv = document.createElement('div');
    sourcesDiv.className = 'sources mt-3';
    sourcesDiv.innerHTML = `
        <div class="card">
            <div class="card-header">
                <h6 class="mb-0">
                    <i class="fas fa-book me-2"></i>参考来源
                </h6>
            </div>
            <div class="card-body">
                ${sources.map((source, index) => `
                    <div class="mb-2">
                        <strong>来源 ${index + 1}:</strong>
                        <p class="mb-1 text-muted">${source.content.substring(0, 200)}...</p>
                        <small class="text-muted">
                            文件: ${source.metadata.source || '未知'}
                        </small>
                    </div>
                `).join('')}
            </div>
        </div>
    `;

    messagesContainer.appendChild(sourcesDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// 更新查询状态
function updateQueryStatus(message, isError = false) {
    const statusElement = document.getElementById('query-status');
    if (statusElement) {
        statusElement.textContent = message;
        statusElement.className = isError ? 'form-text text-danger' : 'form-text text-muted';
    }
}

// 切换对话模式
function toggleConversationMode() {
    conversationMode = !conversationMode;
    const buttonText = document.getElementById('conversation-mode-text');

    if (conversationMode) {
        buttonText.textContent = '关闭对话模式';
        showAlert('对话模式已开启', 'success');
    } else {
        buttonText.textContent = '开启对话模式';
        showAlert('对话模式已关闭', 'info');
    }
}

// 清空对话
async function clearConversation() {
    try {
        const response = await fetch(`${API_BASE}/conversation`, {
            method: 'DELETE'
        });

        if (response.ok) {
            // 清空聊天界面
            const messagesContainer = document.getElementById('chat-messages');
            messagesContainer.innerHTML = `
                <div class="text-center text-muted py-3">
                    <i class="fas fa-comments fa-3x mb-3"></i>
                    <p>对话历史已清空，开始新的对话吧！</p>
                </div>
            `;

            showAlert('对话历史已清空', 'success');
        } else {
            throw new Error('清空对话失败');
        }
    } catch (error) {
        console.error('清空对话失败:', error);
        showAlert('清空对话失败，请重试', 'error');
    }
}

// 导出对话
function exportConversation() {
    const messages = document.querySelectorAll('.message');
    let exportText = '# 对话历史\n\n';

    messages.forEach(message => {
        const role = message.classList.contains('user') ? '用户' : 'AI助手';
        const content = message.querySelector('.message-text')?.textContent || '';
        const time = message.querySelector('.message-time')?.textContent || '';

        exportText += `## ${role} (${time})\n${content}\n\n`;
    });

    // 创建下载链接
    const blob = new Blob([exportText], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `conversation_${new Date().toISOString().slice(0, 10)}.md`;
    a.click();
    URL.revokeObjectURL(url);
}

// 搜索文档
async function searchDocuments() {
    const query = document.getElementById('search-input').value.trim();
    const k = parseInt(document.getElementById('search-k').value) || 10;
    const includeScores = document.getElementById('include-scores').checked;

    if (!query) {
        showAlert('请输入搜索关键词', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/search`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                query: query,
                k: k,
                include_scores: includeScores
            })
        });

        if (response.ok) {
            const result = await response.json();
            displaySearchResults(result);
        } else {
            throw new Error('搜索失败');
        }
    } catch (error) {
        console.error('搜索失败:', error);
        showAlert('搜索失败，请重试', 'error');
    }
}

// 显示搜索结果
function displaySearchResults(result) {
    const resultsContainer = document.getElementById('search-results');
    const countElement = document.getElementById('search-results-count');

    countElement.textContent = result.total_found;

    if (result.results.length === 0) {
        resultsContainer.innerHTML = `
            <div class="text-center text-muted py-4">
                <i class="fas fa-search fa-3x mb-3"></i>
                <p>未找到相关文档</p>
            </div>
        `;
        return;
    }

    resultsContainer.innerHTML = result.results.map((item, index) => `
        <div class="search-result p-3 mb-3 position-relative">
            ${item.similarity_score !== undefined ? `
                <div class="search-score">
                    ${(item.similarity_score * 100).toFixed(1)}%
                </div>
            ` : ''}
            <div class="mb-2">
                <strong>结果 ${index + 1}:</strong>
            </div>
            <div class="mb-2">${highlightKeywords(item.content, result.query)}</div>
            <div class="small text-muted">
                <strong>来源:</strong> ${item.metadata.source || '未知'}
                ${item.metadata.category ? `| <strong>分类:</strong> ${item.metadata.category}` : ''}
            </div>
        </div>
    `).join('');
}

// 高亮关键词
function highlightKeywords(text, query) {
    if (!query) return text;

    const keywords = query.split(/\s+/).filter(word => word.length > 1);
    let highlightedText = text;

    keywords.forEach(keyword => {
        const regex = new RegExp(`(${keyword})`, 'gi');
        highlightedText = highlightedText.replace(regex, '<span class="highlight">$1</span>');
    });

    return highlightedText;
}

// 加载系统信息
async function loadSystemInfo() {
    try {
        const response = await fetch('/api/info');
        if (response.ok) {
            const info = await response.json();
            updateSystemInfo(info);
        }
    } catch (error) {
        console.error('加载系统信息失败:', error);
    }
}

// 更新系统信息显示
function updateSystemInfo(info) {
    const systemInfoElement = document.getElementById('system-info');
    if (systemInfoElement) {
        systemInfoElement.innerHTML = `
            <div class="mb-3">
                <label class="form-label">应用名称</label>
                <div>${info.name}</div>
            </div>
            <div class="mb-3">
                <label class="form-label">版本号</label>
                <div>${info.version}</div>
            </div>
            <div class="mb-3">
                <label class="form-label">功能特性</label>
                <ul class="list-unstyled">
                    ${info.features.map(feature => `<li><i class="fas fa-check text-success me-2"></i>${feature}</li>`).join('')}
                </ul>
            </div>
        `;
    }
}

// 刷新统计信息
async function refreshStats() {
    try {
        const response = await fetch(`${API_BASE}/stats`);
        if (response.ok) {
            const stats = await response.json();
            updateStatsDisplay(stats);
        }
    } catch (error) {
        console.error('获取统计信息失败:', error);
    }
}

// 更新统计信息显示
function updateStatsDisplay(stats) {
    const docCountElement = document.getElementById('doc-count');
    const embeddingModelElement = document.getElementById('embedding-model');
    const chatModelElement = document.getElementById('chat-model');

    if (docCountElement) docCountElement.textContent = stats.total_documents || 0;
    if (embeddingModelElement) embeddingModelElement.textContent = stats.embedding_model || '-';
    if (chatModelElement) chatModelElement.textContent = stats.chat_model || '-';
}

// 刷新文档列表
async function refreshDocuments() {
    try {
        const response = await fetch(`${API_BASE}/documents`);
        if (response.ok) {
            const documents = await response.json();
            displayDocuments(documents);
        }
    } catch (error) {
        console.error('获取文档列表失败:', error);
    }
}

// 显示文档列表
function displayDocuments(documents) {
    const documentsList = document.getElementById('documents-list');

    if (documents.length === 0) {
        documentsList.innerHTML = `
            <div class="text-center text-muted py-4">
                <i class="fas fa-inbox fa-3x mb-3"></i>
                <p>暂无文档</p>
            </div>
        `;
        return;
    }

    documentsList.innerHTML = documents.map(doc => `
        <div class="document-card col-md-6 col-lg-4 mb-3">
            <div class="card h-100">
                <div class="card-body">
                    <div class="document-icon text-primary mb-3">
                        ${getFileIcon(doc.extension)}
                    </div>
                    <h6 class="card-title text-truncate" title="${doc.name}">${doc.name}</h6>
                    <p class="document-size">${formatFileSize(doc.size)}</p>
                    <div class="text-muted small">
                        <div>修改时间: ${new Date(doc.modified_time * 1000).toLocaleString()}</div>
                    </div>
                </div>
                <div class="card-footer bg-transparent">
                    <button class="btn btn-sm btn-outline-danger w-100" onclick="deleteDocument('${doc.path}')">
                        <i class="fas fa-trash me-1"></i>删除
                    </button>
                </div>
            </div>
        </div>
    `).join('');
}

// 获取文件图标
function getFileIcon(extension) {
    const iconMap = {
        '.pdf': '<i class="fas fa-file-pdf"></i>',
        '.doc': '<i class="fas fa-file-word"></i>',
        '.docx': '<i class="fas fa-file-word"></i>',
        '.xls': '<i class="fas fa-file-excel"></i>',
        '.xlsx': '<i class="fas fa-file-excel"></i>',
        '.txt': '<i class="fas fa-file-alt"></i>',
        '.md': '<i class="fas fa-file-code"></i>',
        '.html': '<i class="fas fa-file-code"></i>',
        '.htm': '<i class="fas fa-file-code"></i>'
    };

    return iconMap[extension.toLowerCase()] || '<i class="fas fa-file"></i>';
}

// 格式化文件大小
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';

    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));

    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// 删除文档
async function deleteDocument(filePath) {
    if (!confirm('确定要删除这个文档吗？此操作不可撤销。')) {
        return;
    }

    try {
        // 首先需要获取文档ID，这需要额外的API调用
        // 这里简化处理，实际实现可能需要更多逻辑
        showAlert('删除功能需要后端支持文档ID映射', 'info');
    } catch (error) {
        console.error('删除文档失败:', error);
        showAlert('删除文档失败，请重试', 'error');
    }
}

// 检查系统健康状态
async function checkSystemHealth() {
    try {
        const response = await fetch('/health');
        if (response.ok) {
            const health = await response.json();
            updateHealthStatus(health);
        } else {
            updateHealthStatus({ status: 'error' });
        }
    } catch (error) {
        updateHealthStatus({ status: 'error' });
    }
}

// 更新健康状态显示
function updateHealthStatus(health) {
    const statusIndicator = document.getElementById('status-indicator');
    const statusText = document.getElementById('status-text');

    if (health.status === 'healthy') {
        statusIndicator.className = 'badge bg-success';
        statusIndicator.textContent = '在线';
        statusText.textContent = '系统运行正常';
    } else {
        statusIndicator.className = 'badge bg-danger';
        statusIndicator.textContent = '离线';
        statusText.textContent = '系统异常';
    }
}

// 更新系统配置
async function updateSystemConfig() {
    const systemPrompt = document.getElementById('system-prompt').value.trim();
    const chunkSize = parseInt(document.getElementById('chunk-size').value);
    const chunkOverlap = parseInt(document.getElementById('chunk-overlap').value);

    const config = {};

    if (systemPrompt) config.system_prompt = systemPrompt;
    if (chunkSize) config.chunk_size = chunkSize;
    if (chunkOverlap) config.chunk_overlap = chunkOverlap;

    try {
        const response = await fetch(`${API_BASE}/config`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(config)
        });

        if (response.ok) {
            const result = await response.json();
            showAlert('系统配置更新成功', 'success');
        } else {
            throw new Error('更新配置失败');
        }
    } catch (error) {
        console.error('更新系统配置失败:', error);
        showAlert('更新系统配置失败，请重试', 'error');
    }
}

// 确认重置数据库
function confirmResetDatabase() {
    if (!confirm('确定要重置知识库吗？这将删除所有文档和对话历史，此操作不可撤销！')) {
        return;
    }

    if (!confirm('请再次确认：您真的要重置整个知识库吗？')) {
        return;
    }

    resetDatabase();
}

// 重置数据库
async function resetDatabase() {
    try {
        const response = await fetch(`${API_BASE}/database/reset`, {
            method: 'DELETE'
        });

        if (response.ok) {
            showAlert('知识库已重置', 'success');
            // 刷新页面
            setTimeout(() => {
                location.reload();
            }, 2000);
        } else {
            throw new Error('重置失败');
        }
    } catch (error) {
        console.error('重置数据库失败:', error);
        showAlert('重置数据库失败，请重试', 'error');
    }
}

// 显示提示信息
function showAlert(message, type = 'info') {
    // 创建提示框
    const alert = document.createElement('div');
    alert.className = `alert alert-${type} alert-dismissible fade show position-fixed`;
    alert.style.cssText = 'top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
    alert.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;

    document.body.appendChild(alert);

    // 3秒后自动关闭
    setTimeout(() => {
        if (alert.parentNode) {
            alert.remove();
        }
    }, 3000);
}

// 工具函数：显示模态框
function showModal(title, body, confirmCallback) {
    const modal = document.getElementById('commonModal');
    const modalTitle = document.getElementById('modalTitle');
    const modalBody = document.getElementById('modalBody');
    const modalConfirm = document.getElementById('modalConfirm');

    modalTitle.textContent = title;
    modalBody.textContent = body;

    if (confirmCallback) {
        modalConfirm.onclick = () => {
            confirmCallback();
            bootstrap.Modal.getInstance(modal).hide();
        };
    }

    const bsModal = new bootstrap.Modal(modal);
    bsModal.show();
}