// 全局变量
let conversationMode = true; // 默认开启对话模式
let deepThinkingMode = false; // 深度思考模式
let webSearchMode = false; // 联网搜索模式
let conversationHistory = [];
let currentDocIds = [];
// 从sessionStorage恢复会话ID，注意处理字符串"null"的情况
let storedSessionId = sessionStorage.getItem('currentSessionId');
let currentSessionId = (storedSessionId && storedSessionId !== 'null') ? storedSessionId : null;
let selectedConversations = new Set(); // 选中的对话会话
let skipChatReset = false; // 跳过聊天界面重置的标志

// 分页状态
let paginationState = {
    page: 1,
    pageSize: 10,
    total: 0,
    totalPages: 0
};

// 页面区域映射
const sectionMap = {
    'chat': 'chat',
    'documents': 'documents',
    'search': 'search',
    'memory': 'memory',
    'settings': 'settings'
};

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

    // 绑定深度思考开关事件
    bindDeepThinkingToggle();

    // 绑定联网搜索开关事件
    bindWebSearchToggle();

    // 加载系统信息
    loadSystemInfo();

    // 加载知识库统计
    refreshStats();

    // 加载文档列表
    refreshDocuments();

    // 加载对话列表
    refreshConversationList();

    // 检查系统健康状态
    checkSystemHealth();

    // 初始化对话模式（默认开启并创建新会话）
    initConversationMode();

    // 恢复上次访问的页面
    restoreLastSection();
}

// 恢复上次访问的页面
function restoreLastSection() {
    // 优先使用 URL hash
    const hash = window.location.hash.substring(1);
    if (hash && document.getElementById(hash)) {
        switchSection(hash);
        return;
    }

    // 其次使用 localStorage
    const lastSection = localStorage.getItem('currentSection');
    if (lastSection && document.getElementById(lastSection)) {
        switchSection(lastSection);
    }
}

// 初始化对话模式
async function initConversationMode() {
    console.log('[initConversationMode] 开始初始化, currentSessionId:', currentSessionId);

    // 如果已有会话ID（从sessionStorage恢复），验证会话是否存在并加载
    if (currentSessionId) {
        console.log('[initConversationMode] 尝试恢复会话:', currentSessionId);
        try {
            const response = await fetch(`${API_BASE}/conversation/${currentSessionId}`);
            console.log('[initConversationMode] API响应状态:', response.status);

            if (response.ok) {
                const data = await response.json();
                console.log('[initConversationMode] 会话数据:', data);

                // 会话存在，更新UI显示
                document.getElementById('current-session-info').textContent = `会话ID: ${currentSessionId.substring(0, 8)}...`;
                // 如果有历史消息，显示它们
                if (data.messages && data.messages.length > 0) {
                    displayChatMessages(data.messages);
                }
                console.log('[initConversationMode] 会话恢复成功');
                return;
            }
        } catch (error) {
            console.error('[initConversationMode] 恢复会话失败:', error);
        }
        // 会话不存在或获取失败，清除无效的sessionId
        console.log('[initConversationMode] 会话无效，清除sessionStorage');
        currentSessionId = null;
        sessionStorage.removeItem('currentSessionId');
    }

    // 没有有效会话，显示空白状态（不创建新会话）
    console.log('[initConversationMode] 无有效会话，等待用户发送消息时创建');
    document.getElementById('current-session-info').textContent = '新对话';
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

// 绑定深度思考开关事件
function bindDeepThinkingToggle() {
    const toggle = document.getElementById('deep-thinking-toggle');
    const hint = document.getElementById('deep-thinking-hint');

    if (toggle) {
        // 从 localStorage 恢复状态
        const savedState = localStorage.getItem('deepThinkingMode');
        if (savedState !== null) {
            deepThinkingMode = savedState === 'true';
            toggle.checked = deepThinkingMode;
            if (hint) {
                hint.style.display = deepThinkingMode ? 'inline' : 'none';
            }
        }

        toggle.addEventListener('change', function() {
            deepThinkingMode = this.checked;
            // 保存状态到 localStorage
            localStorage.setItem('deepThinkingMode', deepThinkingMode);
            if (hint) {
                hint.style.display = this.checked ? 'inline' : 'none';
            }
            console.log('[深度思考模式]', deepThinkingMode ? '已开启' : '已关闭');
        });
    }
}

// 绑定联网搜索开关事件
function bindWebSearchToggle() {
    const toggle = document.getElementById('web-search-toggle');
    const hint = document.getElementById('web-search-hint');

    if (toggle) {
        // 从 localStorage 恢复状态
        const savedState = localStorage.getItem('webSearchMode');
        if (savedState !== null) {
            webSearchMode = savedState === 'true';
            toggle.checked = webSearchMode;
            if (hint) {
                hint.style.display = webSearchMode ? 'inline' : 'none';
            }
        }

        toggle.addEventListener('change', function() {
            webSearchMode = this.checked;
            // 保存状态到 localStorage
            localStorage.setItem('webSearchMode', webSearchMode);
            if (hint) {
                hint.style.display = this.checked ? 'inline' : 'none';
            }
            console.log('[联网搜索模式]', webSearchMode ? '已开启' : '已关闭');
        });
    }
}

// 显示指定内容区域
function showSection(sectionId) {
    // 获取之前的页面
    const previousSection = localStorage.getItem('currentSection');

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

        // 保存当前页面到 localStorage 和 URL hash
        localStorage.setItem('currentSection', sectionId);
        history.replaceState(null, null, '#' + sectionId);

        // 如果从其他页面进入智能问答页面，重置为新对话（除非是加载历史对话）
        if (sectionId === 'chat' && previousSection && previousSection !== 'chat') {
            if (skipChatReset) {
                skipChatReset = false; // 重置标志
            } else {
                clearCurrentConversation();
            }
        }
    }
}

// 切换到指定区域（别名函数）
function switchSection(sectionId) {
    showSection(sectionId);

    // 更新导航状态
    document.querySelectorAll('.nav-link').forEach(navLink => {
        navLink.classList.remove('active');
        if (navLink.getAttribute('href') === '#' + sectionId) {
            navLink.classList.add('active');
        }
    });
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
            addPendingFiles(e.target.files);
            fileInput.value = ''; // 清空以便重复选择相同文件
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
            addPendingFiles(e.dataTransfer.files);
        });
    }
}

// 待上传文件列表
let pendingFiles = [];
let uploadCompleted = false; // 标记上传是否已完成

// 添加待上传文件
function addPendingFiles(files) {
    // 如果上次上传已完成，清空列表重新开始
    if (uploadCompleted) {
        pendingFiles = [];
        uploadCompleted = false;
    }

    for (let i = 0; i < files.length; i++) {
        const file = files[i];
        // 检查是否已存在相同文件名
        if (!pendingFiles.some(f => f.name === file.name)) {
            pendingFiles.push(file);
        }
    }
    updatePendingFilesUI();
}

// 更新待上传文件UI
function updatePendingFilesUI() {
    const container = document.getElementById('pending-files');
    const list = document.getElementById('pending-files-list');
    const countEl = document.getElementById('pending-count');

    if (pendingFiles.length === 0) {
        container.style.display = 'none';
        return;
    }

    container.style.display = 'block';
    countEl.textContent = pendingFiles.length;

    list.innerHTML = pendingFiles.map((file, index) => `
        <li class="list-group-item d-flex justify-content-between align-items-center py-2">
            <div>
                <span class="text-primary me-2">${getFileIconByName(file.name)}</span>
                <span>${escapeHtml(file.name)}</span>
                <small class="text-muted ms-2">(${formatFileSize(file.size)})</small>
            </div>
            <button class="btn btn-sm btn-outline-danger" onclick="removePendingFile(${index})">
                <i class="fas fa-times"></i>
            </button>
        </li>
    `).join('');
}

// 根据文件名获取图标
function getFileIconByName(filename) {
    const ext = '.' + filename.split('.').pop().toLowerCase();
    return getFileIcon(ext);
}

// 移除单个待上传文件
function removePendingFile(index) {
    pendingFiles.splice(index, 1);
    updatePendingFilesUI();
}

// 清空待上传文件
function clearPendingFiles() {
    pendingFiles = [];
    uploadCompleted = false;
    updatePendingFilesUI();
}

// 确认上传
async function confirmUpload() {
    if (pendingFiles.length === 0) return;
    await handleFileUpload(pendingFiles);
}

// 处理文件上传
async function handleFileUpload(files) {
    if (files.length === 0) return;

    const category = document.getElementById('document-category').value;
    const progressBar = document.getElementById('upload-progress');
    const progress = progressBar.querySelector('.progress-bar');
    const status = document.getElementById('upload-status');

    // 初始化上传状态
    const uploadStatus = files.map(() => ({ status: 'pending', message: '' }));

    try {
        progressBar.style.display = 'block';
        let uploadedCount = 0;
        let failedCount = 0;

        for (let i = 0; i < files.length; i++) {
            const file = files[i];

            // 更新状态
            status.textContent = `上传中... (${i + 1}/${files.length}) ${file.name}`;
            uploadStatus[i].status = 'uploading';
            updatePendingFilesWithStatus(uploadStatus);

            // 准备表单数据
            const formData = new FormData();
            formData.append('file', file);
            formData.append('category', category);

            try {
                // 上传文件
                const response = await fetch(`${API_BASE}/upload`, {
                    method: 'POST',
                    body: formData
                });

                if (response.ok) {
                    const result = await response.json();
                    uploadedCount++;
                    currentDocIds.push(...result.doc_ids);
                    uploadStatus[i].status = 'success';
                    uploadStatus[i].message = '上传成功';
                } else {
                    const error = await response.json().catch(() => ({}));
                    failedCount++;
                    uploadStatus[i].status = 'error';
                    uploadStatus[i].message = error.detail || '上传失败';
                }
            } catch (err) {
                failedCount++;
                uploadStatus[i].status = 'error';
                uploadStatus[i].message = '网络错误';
            }

            updatePendingFilesWithStatus(uploadStatus);

            // 更新进度条
            const progressPercent = ((i + 1) / files.length) * 100;
            progress.style.width = `${progressPercent}%`;
        }

        // 完成上传
        if (failedCount === 0) {
            status.textContent = `全部完成! 成功上传 ${uploadedCount} 个文件`;
            progress.classList.remove('bg-danger');
            progress.classList.add('bg-success');
        } else {
            status.textContent = `上传完成: ${uploadedCount} 成功, ${failedCount} 失败`;
            if (uploadedCount === 0) {
                progress.classList.add('bg-danger');
            } else {
                progress.classList.add('bg-warning');
            }
        }

        // 标记上传已完成
        uploadCompleted = true;

        // 刷新文档列表
        refreshDocuments();
        refreshStats();

        // 5秒后隐藏进度条，但保留文件列表显示状态
        setTimeout(() => {
            progressBar.style.display = 'none';
            progress.style.width = '0%';
            progress.classList.remove('bg-success', 'bg-danger', 'bg-warning');
        }, 3000);

    } catch (error) {
        console.error('上传文件时出错:', error);
        status.textContent = '上传失败，请重试';
        progress.classList.add('bg-danger');
    }
}

// 更新待上传文件UI（带状态）
function updatePendingFilesWithStatus(statusList) {
    const list = document.getElementById('pending-files-list');

    list.innerHTML = pendingFiles.map((file, index) => {
        const fileStatus = statusList[index] || { status: 'pending', message: '' };
        let statusIcon = '';
        let statusClass = '';

        switch (fileStatus.status) {
            case 'uploading':
                statusIcon = '<i class="fas fa-spinner fa-spin text-primary"></i>';
                statusClass = '';
                break;
            case 'success':
                statusIcon = '<i class="fas fa-check-circle text-success"></i>';
                statusClass = 'list-group-item-success';
                break;
            case 'error':
                statusIcon = '<i class="fas fa-times-circle text-danger" title="' + escapeHtml(fileStatus.message) + '"></i>';
                statusClass = 'list-group-item-danger';
                break;
            default:
                statusIcon = '<i class="fas fa-clock text-muted"></i>';
        }

        return `
            <li class="list-group-item d-flex justify-content-between align-items-center py-2 ${statusClass}">
                <div>
                    <span class="me-2">${statusIcon}</span>
                    <span class="text-primary me-2">${getFileIconByName(file.name)}</span>
                    <span>${escapeHtml(file.name)}</span>
                    <small class="text-muted ms-2">(${formatFileSize(file.size)})</small>
                    ${fileStatus.message && fileStatus.status === 'error' ? `<small class="text-danger ms-2">${escapeHtml(fileStatus.message)}</small>` : ''}
                </div>
                ${fileStatus.status === 'pending' ? `
                    <button class="btn btn-sm btn-outline-danger" onclick="removePendingFile(${index})">
                        <i class="fas fa-times"></i>
                    </button>
                ` : ''}
            </li>
        `;
    }).join('');
}

// 提问（流式响应）
async function askQuestion() {
    const input = document.getElementById('question-input');
    const question = input.value.trim();

    if (!question) return;

    // 如果没有当前会话，先创建一个新会话
    if (!currentSessionId) {
        console.log('[askQuestion] 没有会话，先创建新会话');
        try {
            const response = await fetch(`${API_BASE}/conversation/new`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: 'default' })
            });

            if (response.ok) {
                const data = await response.json();
                currentSessionId = data.session_id;
                sessionStorage.setItem('currentSessionId', currentSessionId);
                document.getElementById('current-session-info').textContent = `会话ID: ${currentSessionId.substring(0, 8)}...`;
                console.log('[askQuestion] 新会话创建成功:', currentSessionId);
            } else {
                console.error('[askQuestion] 创建会话失败');
                showAlert('创建会话失败，请重试', 'error');
                return;
            }
        } catch (error) {
            console.error('[askQuestion] 创建会话异常:', error);
            showAlert('创建会话失败，请重试', 'error');
            return;
        }
    }

    // 清空输入框
    input.value = '';

    // 添加用户消息到聊天界面
    addMessage('user', question);

    // 创建AI回复消息占位
    const messageId = addMessage('assistant', '', false);
    const messageElement = document.getElementById(messageId);
    const messageContentDiv = messageElement.querySelector('.message-content');
    const messageTextDiv = messageElement.querySelector('.message-text');

    // 调试日志
    console.log('[askQuestion] conversationMode:', conversationMode, 'currentSessionId:', currentSessionId, 'deepThinkingMode:', deepThinkingMode);

    if (!messageTextDiv) {
        console.error('无法找到 .message-text 元素');
        return;
    }

    // 获取消息容器，用于滚动控制
    const messagesContainer = document.getElementById('chat-messages');
    let userScrolled = false;

    // 监听用户滚动
    const scrollHandler = () => {
        const isAtBottom = messagesContainer.scrollHeight - messagesContainer.scrollTop - messagesContainer.clientHeight < 50;
        userScrolled = !isAtBottom;
    };
    messagesContainer.addEventListener('scroll', scrollHandler);

    try {
        const requestBody = {
            question: question,
            use_conversation: conversationMode,
            session_id: currentSessionId,
            k: 5,
            deep_thinking: deepThinkingMode,
            web_search: webSearchMode
        };
        console.log('[askQuestion] 请求参数:', JSON.stringify(requestBody));

        const response = await fetch(`${API_BASE}/query/stream`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(requestBody)
        });

        if (!response.ok) {
            throw new Error('查询失败');
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullContent = '';
        let thinkingContent = '';
        let sources = [];
        let isDeepThinking = false;
        let isWebSearch = false;
        let webSearchResults = [];

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value, { stream: true });
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));

                        if (data.type === 'meta') {
                            // 处理元数据（来源信息）
                            sources = data.sources || [];
                            isDeepThinking = data.deep_thinking || false;
                            isWebSearch = data.web_search || false;
                            webSearchResults = data.web_search_results || [];
                            console.log('[askQuestion] 深度思考模式:', isDeepThinking, '联网搜索:', isWebSearch);
                            if (data.session_id && !currentSessionId) {
                                currentSessionId = data.session_id;
                                document.getElementById('current-session-info').textContent = `会话ID: ${data.session_id.substring(0, 8)}...`;
                            }
                        } else if (data.type === 'web_search_status') {
                            // 处理联网搜索状态
                            handleWebSearchStatus(messageTextDiv, data, fullContent);
                            if (!userScrolled) {
                                messagesContainer.scrollTop = messagesContainer.scrollHeight;
                            }
                        } else if (data.type === 'thinking') {
                            // 追加思考内容（仅在深度思考模式下才会收到此类型）
                            thinkingContent += data.content;
                            // 渲染思考内容（带折叠）
                            renderThinkingAndContent(messageTextDiv, thinkingContent, fullContent, true);
                            if (!userScrolled) {
                                messagesContainer.scrollTop = messagesContainer.scrollHeight;
                            }
                        } else if (data.type === 'content') {
                            // 追加内容
                            fullContent += data.content;
                            // 根据是否开启深度思考来决定渲染方式
                            if (isDeepThinking) {
                                // 深度思考模式：分离显示思考和回答
                                renderThinkingAndContent(messageTextDiv, thinkingContent, fullContent, true);
                            } else {
                                // 普通模式：直接渲染，不显示思考区域，但清理思考标签
                                renderThinkingAndContent(messageTextDiv, '', fullContent, false);
                            }
                            // 只有用户没有主动滚动时才自动滚动到底部
                            if (!userScrolled) {
                                messagesContainer.scrollTop = messagesContainer.scrollHeight;
                            }
                        } else if (data.type === 'done') {
                            // 完成
                            updateQueryStatus(`响应时间: ${data.response_time_ms}ms`);
                            // 显示来源
                            if (sources.length > 0) {
                                showSources(sources);
                            }
                            // 如果有联网搜索结果，也显示
                            if (webSearchResults.length > 0) {
                                showWebSearchResults(webSearchResults);
                            }
                        } else if (data.type === 'error') {
                            // 错误 - 显示友好的错误提示
                            const errorHtml = formatErrorMessage(data.error, question);
                            messageTextDiv.innerHTML = errorHtml;
                        }
                    } catch (e) {
                        console.warn('解析SSE数据失败:', e);
                    }
                }
            }
        }

    } catch (error) {
        console.error('查询失败:', error);
        const errorHtml = formatErrorMessage(error.message || '网络连接失败', question);
        messageTextDiv.innerHTML = errorHtml;
    } finally {
        // 移除滚动监听
        messagesContainer.removeEventListener('scroll', scrollHandler);
    }
}

// 消息ID计数器
let messageIdCounter = 0;

// 添加消息到聊天界面
function addMessage(role, content, isLoading = false, sources = []) {
    const messagesContainer = document.getElementById('chat-messages');

    // 清除欢迎消息（如果存在）
    const welcomeMessage = messagesContainer.querySelector('.text-center.text-muted');
    if (welcomeMessage) {
        welcomeMessage.remove();
    }

    // 使用计数器确保ID唯一
    const messageId = 'msg-' + Date.now() + '-' + (++messageIdCounter);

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
        // 对AI回复进行markdown渲染，用户消息保持纯文本
        if (role === 'assistant') {
            // 如果内容为空（流式响应占位），显示加载指示器
            if (content === '') {
                contentHtml = `<div class="message-text"><div class="typing-indicator"><span></span><span></span><span></span></div></div>`;
            } else {
                contentHtml = `<div class="message-text">${marked.parse(content)}</div>`;
            }
        } else {
            contentHtml = `<div class="message-text">${content}</div>`;
        }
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
    const sourcesContainer = document.getElementById('sources-container');
    if (!sourcesContainer) return;

    if (sources.length === 0) {
        sourcesContainer.innerHTML = '<p class="text-muted">暂无参考来源</p>';
        return;
    }

    sourcesContainer.innerHTML = `
        <div class="accordion" id="sourcesAccordion">
            ${sources.map((source, index) => `
                <div class="accordion-item">
                    <h2 class="accordion-header">
                        <button class="accordion-button ${index === 0 ? '' : 'collapsed'}" type="button"
                                data-bs-toggle="collapse" data-bs-target="#source${index}">
                            来源 ${index + 1}: ${source.metadata.source || '未知文档'}
                        </button>
                    </h2>
                    <div id="source${index}" class="accordion-collapse collapse ${index === 0 ? 'show' : ''}">
                        <div class="accordion-body">
                            <small class="text-muted">${source.content}</small>
                        </div>
                    </div>
                </div>
            `).join('')}
        </div>
    `;
}

// 处理联网搜索状态
function handleWebSearchStatus(messageTextDiv, data, currentContent) {
    let statusHtml = '';

    if (data.status === 'searching') {
        statusHtml = `
            <div class="web-search-status">
                <div class="d-flex align-items-center">
                    <div class="spinner-border spinner-border-sm text-primary me-2" role="status">
                        <span class="visually-hidden">搜索中...</span>
                    </div>
                    <span class="text-primary"><i class="fas fa-globe me-1"></i>${data.message}</span>
                </div>
            </div>
        `;
    } else if (data.status === 'completed') {
        statusHtml = `
            <div class="web-search-status web-search-completed">
                <div class="d-flex align-items-center text-success">
                    <i class="fas fa-check-circle me-2"></i>
                    <span>${data.message}</span>
                </div>
            </div>
        `;
    } else if (data.status === 'no_results') {
        statusHtml = `
            <div class="web-search-status web-search-no-results">
                <div class="d-flex align-items-center text-warning">
                    <i class="fas fa-exclamation-circle me-2"></i>
                    <span>${data.message}</span>
                </div>
            </div>
        `;
    } else if (data.status === 'error') {
        statusHtml = `
            <div class="web-search-status web-search-error">
                <div class="d-flex align-items-center text-danger">
                    <i class="fas fa-times-circle me-2"></i>
                    <span>${data.message}</span>
                </div>
            </div>
        `;
    }

    // 更新消息内容
    if (currentContent) {
        messageTextDiv.innerHTML = statusHtml + marked.parse(currentContent);
    } else {
        messageTextDiv.innerHTML = statusHtml;
    }
}

// 显示联网搜索结果
function showWebSearchResults(results) {
    if (!results || results.length === 0) return;

    const sourcesContainer = document.getElementById('sources-container');
    if (!sourcesContainer) return;

    // 获取现有内容
    const existingContent = sourcesContainer.innerHTML;

    // 添加网络搜索结果
    const webResultsHtml = `
        <div class="mt-3">
            <h6 class="text-primary mb-2">
                <i class="fas fa-globe me-1"></i>联网搜索结果
            </h6>
            <div class="list-group list-group-flush">
                ${results.map((result, index) => `
                    <a href="${escapeHtml(result.url)}" target="_blank" class="list-group-item list-group-item-action py-2">
                        <div class="d-flex justify-content-between align-items-start">
                            <div class="me-2">
                                <div class="fw-bold small">${escapeHtml(result.title)}</div>
                                ${result.snippet ? `<small class="text-muted">${escapeHtml(result.snippet).substring(0, 100)}...</small>` : ''}
                            </div>
                            <i class="fas fa-external-link-alt text-muted small"></i>
                        </div>
                    </a>
                `).join('')}
            </div>
        </div>
    `;

    sourcesContainer.innerHTML = existingContent + webResultsHtml;
}

// 更新查询状态
function updateQueryStatus(message, isError = false) {
    const statusContainer = document.getElementById('query-status-container');
    const statusElement = document.getElementById('query-status');

    if (statusElement && statusContainer) {
        if (message) {
            statusContainer.style.display = 'block';

            if (isError) {
                statusElement.innerHTML = `<i class="fas fa-exclamation-circle me-1"></i>${message}`;
                statusElement.className = 'text-danger';
            } else {
                statusElement.innerHTML = `<i class="fas fa-check-circle me-1"></i>${message}`;
                statusElement.className = 'text-success';
            }

            // 成功状态 3 秒后自动隐藏
            if (!isError) {
                setTimeout(() => {
                    statusContainer.style.display = 'none';
                }, 3000);
            }
        } else {
            statusContainer.style.display = 'none';
        }
    }
}

// 渲染思考内容和正文内容
// showThinking: 是否显示思考区域（深度思考模式开启时为true）
function renderThinkingAndContent(container, thinkingContent, mainContent, showThinking = false) {
    let html = '';

    // 清理异常标签的函数
    function cleanAbnormalTags(text) {
        return text
            // 清理思考标签（多种格式）
            .replace(/<think>/gi, '')
            .replace(/<\/think>/gi, '')
            .replace(/<thinking>/gi, '')
            .replace(/<\/thinking>/gi, '')
            .replace(/<\|think\|>/gi, '')
            .replace(/<\|\/think\|>/gi, '')
            // 清理模型可能产生的控制标签
            .replace(/<\|?\\?begin\w*\|?>/gi, '')
            .replace(/<\|?\\?end\w*\|?>/gi, '')
            .replace(/<\|im_start\|>/gi, '')
            .replace(/<\|im_end\|>/gi, '')
            .replace(/<\|assistant\|>/gi, '')
            .replace(/<\|user\|>/gi, '')
            .replace(/<\|system\|>/gi, '')
            // 清理其他可能的异常标签
            .replace(/<\\?begin\w+>/gi, '')
            .replace(/<\\?end\w+>/gi, '')
            .replace(/\[INST\]/gi, '')
            .replace(/\[\/INST\]/gi, '')
            .replace(/<<SYS>>/gi, '')
            .replace(/<<\/SYS>>/gi, '')
            .trim();
    }

    // 清理正文内容（先移除完整的think块，再清理残留标签）
    let cleanContent = mainContent
        .replace(/<think>[\s\S]*?<\/think>/gi, '')
        .replace(/<thinking>[\s\S]*?<\/thinking>/gi, '');
    cleanContent = cleanAbnormalTags(cleanContent);

    // 只有在深度思考模式下才显示思考区域
    if (showThinking && thinkingContent) {
        let cleanThinking = cleanAbnormalTags(thinkingContent);
        if (cleanThinking) {
            html += `
                <div class="thinking-section">
                    <div class="thinking-header" onclick="toggleThinking(this)">
                        <i class="fas fa-brain me-2"></i>
                        <span>思考过程</span>
                        <i class="fas fa-chevron-down thinking-toggle ms-2"></i>
                    </div>
                    <div class="thinking-content">
                        ${marked.parse(cleanThinking)}
                    </div>
                </div>
            `;
        }
    }

    // 显示正文内容
    if (cleanContent) {
        html += marked.parse(cleanContent);
    } else if (!showThinking || !thinkingContent) {
        // 如果都没有内容，显示加载指示器
        html = '<div class="typing-indicator"><span></span><span></span><span></span></div>';
    }

    container.innerHTML = html;
}

// 切换思考内容的展开/折叠
function toggleThinking(header) {
    const section = header.parentElement;
    section.classList.toggle('collapsed');
    const toggle = header.querySelector('.thinking-toggle');
    if (section.classList.contains('collapsed')) {
        toggle.classList.remove('fa-chevron-down');
        toggle.classList.add('fa-chevron-right');
    } else {
        toggle.classList.remove('fa-chevron-right');
        toggle.classList.add('fa-chevron-down');
    }
}

// 格式化错误消息
function formatErrorMessage(error, originalQuestion) {
    // 解析错误类型，提供友好的提示
    let title = '查询失败';
    let detail = error;
    let hint = '';

    const errorLower = error.toLowerCase();

    if (errorLower.includes('connection') || errorLower.includes('network') || errorLower.includes('fetch')) {
        title = '网络连接失败';
        detail = '无法连接到服务器';
        hint = '请检查网络连接后重试';
    } else if (errorLower.includes('timeout')) {
        title = '请求超时';
        detail = '服务器响应时间过长';
        hint = '请稍后重试，或尝试简化您的问题';
    } else if (errorLower.includes('api') || errorLower.includes('openai') || errorLower.includes('llm')) {
        title = 'AI 服务暂时不可用';
        detail = 'AI 模型接口访问失败';
        hint = '请检查 API 配置或稍后重试';
    } else if (errorLower.includes('rate') || errorLower.includes('limit')) {
        title = '请求过于频繁';
        detail = '已达到 API 调用限制';
        hint = '请稍等片刻后再试';
    } else if (errorLower.includes('unauthorized') || errorLower.includes('401') || errorLower.includes('api key')) {
        title = 'API 认证失败';
        detail = 'API 密钥无效或已过期';
        hint = '请检查系统配置中的 API 密钥';
    }

    // 保存原始问题用于重试
    const escapedQuestion = originalQuestion.replace(/'/g, "\\'").replace(/"/g, '&quot;');

    return `
        <div class="error-message">
            <i class="fas fa-exclamation-circle"></i>
            <div class="error-content">
                <div class="error-title">${title}</div>
                <div class="error-detail">${detail}</div>
                ${hint ? `<div class="error-hint"><i class="fas fa-lightbulb me-1"></i>${hint}</div>` : ''}
                <button class="btn btn-sm btn-danger retry-btn" onclick="retryQuestion('${escapedQuestion}')">
                    <i class="fas fa-redo me-1"></i>重试
                </button>
            </div>
        </div>
    `;
}

// 重试问题
function retryQuestion(question) {
    const input = document.getElementById('question-input');
    input.value = question;
    askQuestion();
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
// 文档列表数据缓存
let allDocuments = [];
let selectedDocuments = new Set();

async function refreshDocuments() {
    try {
        const response = await fetch(`${API_BASE}/documents`);
        if (response.ok) {
            allDocuments = await response.json();
            displayedDocuments = allDocuments; // 同步显示文档列表
            displayDocuments(allDocuments);
            document.getElementById('documents-count').textContent = allDocuments.length;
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
            <tr>
                <td colspan="6" class="text-center text-muted py-4">
                    <i class="fas fa-inbox fa-2x mb-2"></i>
                    <p class="mb-0">暂无文档</p>
                </td>
            </tr>
        `;
        return;
    }

    documentsList.innerHTML = documents.map((doc, index) => `
        <tr data-index="${index}">
            <td>
                <input type="checkbox" class="form-check-input doc-checkbox"
                       data-index="${index}" data-path="${escapeHtml(doc.path)}"
                       ${selectedDocuments.has(doc.path) ? 'checked' : ''}
                       onchange="toggleDocSelectionByIndex(${index})">
            </td>
            <td>
                <div class="d-flex align-items-center">
                    <span class="text-primary me-2">${getFileIcon(doc.extension)}</span>
                    <span class="text-truncate" style="max-width: 300px;" title="${escapeHtml(doc.name)}">${escapeHtml(doc.name)}</span>
                </div>
            </td>
            <td>${formatFileSize(doc.size)}</td>
            <td><span class="badge bg-light text-dark">${doc.extension}</span></td>
            <td><small>${new Date(doc.modified_time * 1000).toLocaleString()}</small></td>
            <td style="white-space: nowrap;">
                <button class="btn btn-sm btn-outline-primary me-1" onclick="downloadDocumentByIndex(${index})" title="下载">
                    <i class="fas fa-download"></i>
                </button>
                <button class="btn btn-sm btn-outline-danger" onclick="deleteDocumentByIndex(${index})" title="删除">
                    <i class="fas fa-trash"></i>
                </button>
            </td>
        </tr>
    `).join('');

    // 更新复选框状态和批量删除按钮
    updateSelectAllCheckbox();
    updateBatchDeleteBtn();
}

// 当前显示的文档列表（用于索引访问）
let displayedDocuments = [];

// 筛选文档
function filterDocuments() {
    const searchText = document.getElementById('document-filter').value.toLowerCase();
    const category = document.getElementById('category-filter').value;

    displayedDocuments = allDocuments.filter(doc => {
        const matchesSearch = doc.name.toLowerCase().includes(searchText);
        const matchesCategory = !category || (doc.category === category);
        return matchesSearch && matchesCategory;
    });

    displayDocuments(displayedDocuments);
}

// 切换单个文档选中状态（通过索引）
function toggleDocSelectionByIndex(index) {
    const doc = displayedDocuments[index] || allDocuments[index];
    if (!doc) return;

    const path = doc.path;
    if (selectedDocuments.has(path)) {
        selectedDocuments.delete(path);
    } else {
        selectedDocuments.add(path);
    }
    updateBatchDeleteBtn();
    updateSelectAllCheckbox();
}

// 通过索引删除文档
function deleteDocumentByIndex(index) {
    const doc = displayedDocuments.length > 0 ? displayedDocuments[index] : allDocuments[index];
    if (!doc) return;
    showDocDeleteConfirm(doc.path, doc.name);
}

// 显示文档删除确认弹窗
function showDocDeleteConfirm(filePath, fileName) {
    const modal = new bootstrap.Modal(document.getElementById('deleteConfirmModal'));
    const messageEl = document.getElementById('delete-confirm-message');
    const confirmBtn = document.getElementById('confirm-delete-btn');

    messageEl.innerHTML = `确定要删除文档 <strong>"${escapeHtml(fileName)}"</strong> 吗？<br><small class="text-muted">此操作不可撤销。</small>`;

    // 移除旧的事件监听
    const newConfirmBtn = confirmBtn.cloneNode(true);
    confirmBtn.parentNode.replaceChild(newConfirmBtn, confirmBtn);

    // 添加新的事件监听
    newConfirmBtn.addEventListener('click', async () => {
        await deleteDocument(filePath);
        modal.hide();
    });

    modal.show();
}

// 通过索引下载文档
function downloadDocumentByIndex(index) {
    const doc = displayedDocuments.length > 0 ? displayedDocuments[index] : allDocuments[index];
    if (!doc) return;
    downloadDocument(doc.path);
}

// 下载文档
function downloadDocument(filePath) {
    const downloadUrl = `${API_BASE}/documents/download?path=${encodeURIComponent(filePath)}`;
    // 创建隐藏的a标签触发下载
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.style.display = 'none';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

// 全选/取消全选
function toggleSelectAllDocs() {
    const selectAll = document.getElementById('select-all-docs');
    const checkboxes = document.querySelectorAll('.doc-checkbox');

    checkboxes.forEach(cb => {
        cb.checked = selectAll.checked;
        const path = cb.dataset.path;
        if (path) {
            if (selectAll.checked) {
                selectedDocuments.add(path);
            } else {
                selectedDocuments.delete(path);
            }
        }
    });

    updateBatchDeleteBtn();
}

// 更新全选复选框状态
function updateSelectAllCheckbox() {
    const selectAll = document.getElementById('select-all-docs');
    const checkboxes = document.querySelectorAll('.doc-checkbox');
    const checkedCount = document.querySelectorAll('.doc-checkbox:checked').length;

    if (checkboxes.length === 0) {
        selectAll.checked = false;
        selectAll.indeterminate = false;
    } else if (checkedCount === 0) {
        selectAll.checked = false;
        selectAll.indeterminate = false;
    } else if (checkedCount === checkboxes.length) {
        selectAll.checked = true;
        selectAll.indeterminate = false;
    } else {
        selectAll.checked = false;
        selectAll.indeterminate = true;
    }
}

// 更新批量删除按钮显示
function updateBatchDeleteBtn() {
    const btn = document.getElementById('batch-delete-btn');
    if (selectedDocuments.size > 0) {
        btn.style.display = 'inline-block';
        btn.innerHTML = `<i class="fas fa-trash me-1"></i>删除选中 (${selectedDocuments.size})`;
    } else {
        btn.style.display = 'none';
    }
}

// 批量删除文档（显示确认弹窗）
function batchDeleteDocuments() {
    if (selectedDocuments.size === 0) return;

    const modal = new bootstrap.Modal(document.getElementById('deleteConfirmModal'));
    const messageEl = document.getElementById('delete-confirm-message');
    const confirmBtn = document.getElementById('confirm-delete-btn');

    messageEl.innerHTML = `确定要删除选中的 <strong>${selectedDocuments.size}</strong> 个文档吗？<br><small class="text-muted">此操作不可撤销。</small>`;

    // 移除旧的事件监听
    const newConfirmBtn = confirmBtn.cloneNode(true);
    confirmBtn.parentNode.replaceChild(newConfirmBtn, confirmBtn);

    // 添加新的事件监听
    newConfirmBtn.addEventListener('click', async () => {
        await performBatchDeleteDocuments();
        modal.hide();
    });

    modal.show();
}

// 执行批量删除文档
async function performBatchDeleteDocuments() {
    const paths = Array.from(selectedDocuments);
    let successCount = 0;
    let failCount = 0;

    for (const path of paths) {
        try {
            const response = await fetch(`${API_BASE}/documents/file?path=${encodeURIComponent(path)}`, {
                method: 'DELETE'
            });
            if (response.ok) {
                successCount++;
            } else {
                failCount++;
            }
        } catch (error) {
            failCount++;
        }
    }

    selectedDocuments.clear();
    updateBatchDeleteBtn();
    refreshDocuments();

    if (failCount === 0) {
        showAlert(`成功删除 ${successCount} 个文档`, 'success');
    } else {
        showAlert(`删除完成: ${successCount} 成功, ${failCount} 失败`, 'warning');
    }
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
    try {
        const response = await fetch(`${API_BASE}/documents/file?path=${encodeURIComponent(filePath)}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            showAlert('文档删除成功', 'success');
            selectedDocuments.delete(filePath);
            refreshDocuments();
        } else {
            const error = await response.json();
            showAlert(`删除失败: ${error.detail || '未知错误'}`, 'error');
        }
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

// ==================== 记忆功能相关函数 ====================

// 开启新对话
function startNewChat() {
    // 如果当前已经是新对话状态，不重复操作
    if (!currentSessionId) {
        showAlert('当前已是新对话', 'info');
        return;
    }

    clearCurrentConversation();
    showAlert('已开启新对话', 'success');
}

// 清空当前对话（重置界面，不创建新会话）
function clearCurrentConversation() {
    console.log('[clearCurrentConversation] 清空当前对话');

    // 清除当前会话
    currentSessionId = null;
    sessionStorage.removeItem('currentSessionId');

    // 更新UI
    document.getElementById('current-session-info').textContent = '新对话';

    // 重置聊天界面为欢迎消息
    resetChatInterface();
}

// 显示对话历史
async function showConversationHistory() {
    // 切换到对话记忆页面
    switchSection('memory');
    // 刷新对话列表
    refreshConversationList();
}

// 显示对话列表
function displayConversationList(conversations) {
    const listContainer = document.getElementById('conversation-list');

    // 清空选中状态
    selectedConversations.clear();
    updateBatchDeleteButton();

    if (!conversations || conversations.length === 0) {
        listContainer.innerHTML = `
            <div class="text-center text-muted py-3">
                <i class="fas fa-history fa-2x mb-2"></i>
                <p>暂无对话会话</p>
            </div>
        `;
        return;
    }

    listContainer.innerHTML = conversations.map(session => {
        // 转义标题中的特殊字符
        const title = session.title || '未命名对话';
        const safeTitle = escapeHtml(title);
        const safeTitleAttr = title.replace(/'/g, "\\'").replace(/"/g, '&quot;');

        return `
        <div class="card mb-2 conversation-item" data-session-id="${session.session_id}" onclick="loadConversation('${session.session_id}')" style="cursor: pointer;">
            <div class="card-body p-3">
                <div class="d-flex justify-content-between align-items-center">
                    <div class="form-check mb-0 me-2" onclick="event.stopPropagation();">
                        <input class="form-check-input" type="checkbox"
                               value="${session.session_id}"
                               id="check-${session.session_id}"
                               onchange="toggleConversationSelection('${session.session_id}')">
                    </div>
                    <div class="flex-grow-1 me-2">
                        <h6 class="card-title mb-1">${safeTitle}</h6>
                        <small class="text-muted">
                            <i class="fas fa-clock me-1"></i>${new Date(session.created_at).toLocaleString()}
                            <span class="ms-2"><i class="fas fa-comments me-1"></i>${session.message_count} 条消息</span>
                        </small>
                    </div>
                    <button class="btn btn-sm btn-outline-danger flex-shrink-0" onclick="event.stopPropagation(); showDeleteConfirm('${session.session_id}', '${safeTitleAttr}')" title="删除">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </div>
        </div>
    `}).join('');
}

// HTML转义函数
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// 加载对话（继续对话）
async function loadConversation(sessionId) {
    currentSessionId = sessionId;

    // 保存会话ID到sessionStorage
    sessionStorage.setItem('currentSessionId', currentSessionId);

    // 更新UI
    document.getElementById('current-session-info').textContent = `会话ID: ${sessionId.substring(0, 8)}...`;

    // 加载对话历史到聊天界面
    try {
        const response = await fetch(`${API_BASE}/conversation/${sessionId}`);

        if (response.ok) {
            const data = await response.json();
            displayChatMessages(data.messages);
        }
    } catch (error) {
        console.error('加载对话失败:', error);
    }

    // 设置标志，跳过聊天界面重置
    skipChatReset = true;

    // 切换到聊天界面
    switchSection('chat');
    showAlert('对话已加载，可以继续提问', 'success');
}

// 在聊天界面显示消息
function displayChatMessages(messages) {
    const chatContainer = document.getElementById('chat-messages');

    if (messages.length === 0) {
        resetChatInterface();
        return;
    }

    chatContainer.innerHTML = messages.map(msg => {
        const role = msg.role === 'human' ? 'user' : 'assistant';
        const avatar = role === 'user' ? '<i class="fas fa-user"></i>' : '<i class="fas fa-robot"></i>';

        let contentHtml;
        if (role === 'assistant') {
            // 解析思考内容和回答内容
            contentHtml = parseThinkingContent(msg.content);
        } else {
            contentHtml = escapeHtml(msg.content);
        }

        return `
            <div class="message ${role}">
                <div class="message-avatar">${avatar}</div>
                <div class="message-content">
                    <div class="message-text">${contentHtml}</div>
                    <div class="message-time">${new Date(msg.timestamp).toLocaleTimeString()}</div>
                </div>
            </div>
        `;
    }).join('');

    // 滚动到底部
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// 解析包含思考内容的消息
function parseThinkingContent(content) {
    // 匹配 <think>...</think> 标签
    const thinkRegex = /<think>([\s\S]*?)<\/think>/i;
    const match = content.match(thinkRegex);

    if (match) {
        const thinkingContent = match[1].trim();
        const answerContent = content.replace(thinkRegex, '').trim();

        let html = '';

        // 显示思考区域
        if (thinkingContent) {
            html += `
                <div class="thinking-section">
                    <div class="thinking-header" onclick="toggleThinking(this)">
                        <i class="fas fa-brain me-2"></i>
                        <span>思考过程</span>
                        <i class="fas fa-chevron-down thinking-toggle ms-2"></i>
                    </div>
                    <div class="thinking-content">
                        ${marked.parse(thinkingContent)}
                    </div>
                </div>
            `;
        }

        // 显示回答内容
        if (answerContent) {
            html += marked.parse(answerContent);
        }

        return html;
    }

    // 没有思考标签，直接渲染
    return marked.parse(content);
}

// 重置聊天界面
function resetChatInterface() {
    const chatContainer = document.getElementById('chat-messages');
    chatContainer.innerHTML = `
        <div class="text-center text-muted py-5">
            <i class="fas fa-comments fa-3x mb-3"></i>
            <p>开始新的对话吧！</p>
            <p class="small">在下方输入框中输入您的问题</p>
        </div>
    `;
}

// 生成对话摘要
async function generateConversationSummary(sessionId) {
    const targetSessionId = sessionId || currentSessionId;

    if (!targetSessionId) {
        showAlert('请先选择对话会话', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/conversation/${targetSessionId}/summary`, {
            method: 'POST'
        });

        if (response.ok) {
            const data = await response.json();
            showModal('对话摘要', data.summary, null);
        } else {
            showAlert('生成摘要失败', 'error');
        }
    } catch (error) {
        console.error('生成摘要失败:', error);
        showAlert('生成摘要失败', 'error');
    }
}

// 搜索知识点
async function searchKnowledgePoints() {
    const query = document.getElementById('knowledge-search-input').value.trim();

    if (!query) {
        showAlert('请输入搜索关键词', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/knowledge/search?query=${encodeURIComponent(query)}&limit=10`);

        if (response.ok) {
            const data = await response.json();
            displayKnowledgeResults(data.results);
        } else {
            showAlert('搜索知识点失败', 'error');
        }
    } catch (error) {
        console.error('搜索知识点失败:', error);
        showAlert('搜索知识点失败', 'error');
    }
}

// 显示知识点搜索结果
function displayKnowledgeResults(results) {
    const resultsContainer = document.getElementById('knowledge-results');

    if (results.length === 0) {
        resultsContainer.innerHTML = `
            <div class="text-center text-muted py-3">
                <i class="fas fa-search fa-2x mb-2"></i>
                <p>未找到相关知识点</p>
            </div>
        `;
        return;
    }

    resultsContainer.innerHTML = results.map(point => `
        <div class="card mb-2">
            <div class="card-body p-3">
                <div class="d-flex justify-content-between align-items-start">
                    <div class="flex-grow-1">
                        <p class="mb-1">${point.knowledge_text}</p>
                        <div class="d-flex align-items-center">
                            <span class="badge bg-primary me-2">重要性: ${point.importance_score.toFixed(2)}</span>
                            <small class="text-muted">
                                <i class="fas fa-calendar me-1"></i>${new Date(point.created_at).toLocaleDateString()}
                            </small>
                        </div>
                    </div>
                    <button class="btn btn-sm btn-outline-primary" onclick="loadConversation('${point.session_id}')" title="查看对话">
                        <i class="fas fa-external-link-alt"></i>
                    </button>
                </div>
            </div>
        </div>
    `).join('');
}

// 刷新对话列表
async function refreshConversationList(page = null) {
    try {
        // 如果没有指定页码，使用当前页
        const targetPage = page || paginationState.page || 1;
        const pageSize = paginationState.pageSize || 10;
        const response = await fetch(`${API_BASE}/conversation?page=${targetPage}&page_size=${pageSize}`);

        if (response.ok) {
            const data = await response.json();

            // 更新分页状态
            paginationState.page = data.pagination.page;
            paginationState.total = data.pagination.total;
            paginationState.totalPages = data.pagination.total_pages;

            // 显示对话列表
            displayConversationList(data.sessions);

            // 更新分页UI
            updatePaginationUI();

            // 重置全选按钮状态
            const selectAllBtn = document.getElementById('select-all-btn');
            if (selectAllBtn) {
                selectAllBtn.innerHTML = '<i class="fas fa-check-square me-1"></i>全选';
            }
        } else {
            console.error('刷新对话列表失败');
            showAlert('刷新对话列表失败', 'error');
        }
    } catch (error) {
        console.error('刷新对话列表失败:', error);
    }
}

// 更新分页UI
function updatePaginationUI() {
    // 更新总数显示
    const totalEl = document.getElementById('conversation-total');
    if (totalEl) {
        totalEl.textContent = paginationState.total;
    }

    // 更新分页信息
    const infoEl = document.getElementById('pagination-info');
    if (infoEl) {
        infoEl.textContent = `第 ${paginationState.page} 页，共 ${paginationState.totalPages} 页`;
    }

    // 更新上一页按钮
    const prevBtn = document.getElementById('prev-page');
    if (prevBtn) {
        if (paginationState.page <= 1) {
            prevBtn.classList.add('disabled');
        } else {
            prevBtn.classList.remove('disabled');
        }
    }

    // 更新下一页按钮
    const nextBtn = document.getElementById('next-page');
    if (nextBtn) {
        if (paginationState.page >= paginationState.totalPages) {
            nextBtn.classList.add('disabled');
        } else {
            nextBtn.classList.remove('disabled');
        }
    }
}

// 切换页面
function changePage(direction) {
    if (direction === 'prev' && paginationState.page > 1) {
        refreshConversationList(paginationState.page - 1);
    } else if (direction === 'next' && paginationState.page < paginationState.totalPages) {
        refreshConversationList(paginationState.page + 1);
    }
}

// 修改每页显示数量
function changePageSize() {
    const select = document.getElementById('page-size-select');
    if (select) {
        paginationState.pageSize = parseInt(select.value);
        paginationState.page = 1; // 重置到第一页
        refreshConversationList(1);
    }
}

// 删除对话
async function deleteConversation(sessionId) {
    console.log('[deleteConversation] 开始删除:', sessionId);
    try {
        const response = await fetch(`${API_BASE}/conversation/${sessionId}`, {
            method: 'DELETE'
        });

        console.log('[deleteConversation] 响应状态:', response.status);

        if (response.ok) {
            showAlert('对话已删除', 'success');

            // 如果删除的是当前会话，清除状态
            if (sessionId === currentSessionId) {
                currentSessionId = null;
                sessionStorage.removeItem('currentSessionId');
                document.getElementById('current-session-info').textContent = '新对话';

                // 如果在智能问答页面，重置界面
                const currentSection = localStorage.getItem('currentSection');
                if (currentSection === 'chat' || !currentSection) {
                    resetChatInterface();
                }
            }

            // 刷新列表
            refreshConversationList(paginationState.page);
        } else {
            const errorText = await response.text();
            console.error('[deleteConversation] 删除失败:', errorText);
            showAlert('删除对话失败', 'error');
        }
    } catch (error) {
        console.error('[deleteConversation] 异常:', error);
        showAlert('删除对话失败: ' + error.message, 'error');
    }
}

// 显示删除确认弹窗
function showDeleteConfirm(sessionId, title) {
    console.log('[showDeleteConfirm] sessionId:', sessionId, 'title:', title);

    if (!sessionId) {
        console.error('[showDeleteConfirm] sessionId 为空');
        showAlert('无法删除：会话ID无效', 'error');
        return;
    }

    const modal = new bootstrap.Modal(document.getElementById('deleteConfirmModal'));
    const messageEl = document.getElementById('delete-confirm-message');
    const confirmBtn = document.getElementById('confirm-delete-btn');

    const displayTitle = title || '未命名对话';
    messageEl.innerHTML = `确定要删除对话 <strong>"${displayTitle}"</strong> 吗？<br><small class="text-muted">此操作不可撤销。</small>`;

    // 移除旧的事件监听
    const newConfirmBtn = confirmBtn.cloneNode(true);
    confirmBtn.parentNode.replaceChild(newConfirmBtn, confirmBtn);

    // 添加新的事件监听
    newConfirmBtn.addEventListener('click', async () => {
        await deleteConversation(sessionId);
        modal.hide();
    });

    modal.show();
}

// 切换对话选择状态
function toggleConversationSelection(sessionId) {
    if (selectedConversations.has(sessionId)) {
        selectedConversations.delete(sessionId);
    } else {
        selectedConversations.add(sessionId);
    }
    updateBatchDeleteButton();
    updateSelectAllButton();
}

// 更新批量删除按钮状态
function updateBatchDeleteButton() {
    const batchDeleteBtn = document.getElementById('conv-batch-delete-btn');
    const selectedCountEl = document.getElementById('selected-count');

    if (batchDeleteBtn && selectedCountEl) {
        selectedCountEl.textContent = selectedConversations.size;

        if (selectedConversations.size > 0) {
            batchDeleteBtn.style.display = 'inline-block';
        } else {
            batchDeleteBtn.style.display = 'none';
        }
    }
}

// 更新全选按钮状态
function updateSelectAllButton() {
    const checkboxes = document.querySelectorAll('#conversation-list .form-check-input');
    const selectAllBtn = document.getElementById('select-all-btn');

    if (selectAllBtn && checkboxes.length > 0) {
        const allSelected = selectedConversations.size === checkboxes.length;
        selectAllBtn.innerHTML = allSelected
            ? '<i class="fas fa-square me-1"></i>取消全选'
            : '<i class="fas fa-check-square me-1"></i>全选';
    }
}

// 全选/取消全选
function toggleSelectAll() {
    const checkboxes = document.querySelectorAll('#conversation-list .form-check-input');

    if (checkboxes.length === 0) {
        showAlert('暂无对话可选择', 'info');
        return;
    }

    const allSelected = selectedConversations.size === checkboxes.length;

    if (allSelected) {
        // 取消全选
        selectedConversations.clear();
        checkboxes.forEach(checkbox => {
            checkbox.checked = false;
        });
    } else {
        // 全选
        checkboxes.forEach(checkbox => {
            checkbox.checked = true;
            selectedConversations.add(checkbox.value);
        });
    }

    updateBatchDeleteButton();
    updateSelectAllButton();
}

// 批量删除对话
function batchDeleteConversations() {
    if (selectedConversations.size === 0) {
        showAlert('请先选择要删除的对话', 'warning');
        return;
    }

    const modal = new bootstrap.Modal(document.getElementById('deleteConfirmModal'));
    const messageEl = document.getElementById('delete-confirm-message');
    const confirmBtn = document.getElementById('confirm-delete-btn');

    messageEl.innerHTML = `确定要删除选中的 <strong>${selectedConversations.size}</strong> 个对话吗？<br><small class="text-muted">此操作不可撤销。</small>`;

    // 移除旧的事件监听
    const newConfirmBtn = confirmBtn.cloneNode(true);
    confirmBtn.parentNode.replaceChild(newConfirmBtn, confirmBtn);

    // 添加新的事件监听
    newConfirmBtn.addEventListener('click', async () => {
        await performBatchDelete();
        modal.hide();
    });

    modal.show();
}

// 执行批量删除
async function performBatchDelete() {
    const sessionIds = Array.from(selectedConversations);
    let successCount = 0;
    let failCount = 0;
    let currentSessionDeleted = false;

    for (const sessionId of sessionIds) {
        try {
            const response = await fetch(`${API_BASE}/conversation/${sessionId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                successCount++;

                // 如果删除的是当前会话
                if (sessionId === currentSessionId) {
                    currentSessionDeleted = true;
                }
            } else {
                failCount++;
            }
        } catch (error) {
            console.error('删除对话失败:', error);
            failCount++;
        }
    }

    // 清空选中状态
    selectedConversations.clear();
    updateBatchDeleteButton();

    // 刷新列表（保持当前页，如果当前页没有数据则回到第一页）
    refreshConversationList(paginationState.page);

    // 如果删除了当前会话，清除状态
    if (currentSessionDeleted) {
        currentSessionId = null;
        sessionStorage.removeItem('currentSessionId');
        document.getElementById('current-session-info').textContent = '新对话';

        // 如果在智能问答页面，重置界面
        const currentSection = localStorage.getItem('currentSection');
        if (currentSection === 'chat' || !currentSection) {
            resetChatInterface();
        }
    }

    // 显示结果
    if (failCount === 0) {
        showAlert(`成功删除 ${successCount} 个对话`, 'success');
    } else {
        showAlert(`删除完成：成功 ${successCount} 个，失败 ${failCount} 个`, 'warning');
    }
}