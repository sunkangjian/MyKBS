"""
对话记忆管理模块
基于Langchain实现长期对话记忆功能
"""

import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from langchain_openai import ChatOpenAI

from .config import settings


class ConversationMemoryDB:
    """对话记忆数据库管理"""

    def __init__(self, db_path: str = "./data/conversation_memory.db"):
        self.db_path = db_path
        self._ensure_database()

    def _ensure_database(self):
        """确保数据库和表存在"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 对话会话表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversation_sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT DEFAULT 'default',
                    title TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    message_count INTEGER DEFAULT 0,
                    metadata TEXT
                )
            """)

            # 对话消息表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversation_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    message_type TEXT,
                    content TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT,
                    FOREIGN KEY (session_id) REFERENCES conversation_sessions (session_id)
                )
            """)

            # 记忆摘要表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversation_summaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    summary_text TEXT,
                    summary_type TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT,
                    FOREIGN KEY (session_id) REFERENCES conversation_sessions (session_id)
                )
            """)

            # 知识点提取表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT,
                    knowledge_text TEXT,
                    importance_score REAL DEFAULT 1.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES conversation_sessions (session_id)
                )
            """)

            conn.commit()

    def create_session(self, user_id: str = "default", title: str = None, metadata: Dict = None) -> str:
        """创建新的对话会话"""
        session_id = str(uuid.uuid4())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO conversation_sessions
                (session_id, user_id, title, metadata)
                VALUES (?, ?, ?, ?)
            """, (session_id, user_id, title or f"对话_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                  json.dumps(metadata or {})))
            conn.commit()

        print(f"[Memory DB] 创建会话成功: session_id={session_id}, user_id={user_id}, title={title}")
        return session_id

    def add_message(self, session_id: str, message_type: str, content: str, metadata: Dict = None):
        """添加对话消息"""
        print(f"[Memory DB] add_message: session_id={session_id}, type={message_type}, content_len={len(content)}")
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # 首先检查会话是否存在
            cursor.execute("SELECT session_id, message_count FROM conversation_sessions WHERE session_id = ?", (session_id,))
            session_row = cursor.fetchone()
            if not session_row:
                print(f"[Memory DB] 错误: 会话 {session_id} 不存在，无法添加消息")
                return

            cursor.execute("""
                INSERT INTO conversation_messages
                (session_id, message_type, content, metadata)
                VALUES (?, ?, ?, ?)
            """, (session_id, message_type, content, json.dumps(metadata or {})))

            # 如果是第一条用户消息，用它作为会话标题
            current_message_count = session_row[1]
            if current_message_count == 0 and message_type == "human":
                # 截取前50个字符作为标题
                title = content[:50] + ("..." if len(content) > 50 else "")
                cursor.execute("""
                    UPDATE conversation_sessions
                    SET updated_at = CURRENT_TIMESTAMP,
                        message_count = message_count + 1,
                        title = ?
                    WHERE session_id = ?
                """, (title, session_id))
                print(f"[Memory DB] 更新会话标题: {title}")
            else:
                cursor.execute("""
                    UPDATE conversation_sessions
                    SET updated_at = CURRENT_TIMESTAMP,
                        message_count = message_count + 1
                    WHERE session_id = ?
                """, (session_id,))

            conn.commit()
            print(f"[Memory DB] 消息保存成功: session_id={session_id}, type={message_type}")

    def get_session_messages(self, session_id: str, limit: int = 50) -> List[Dict]:
        """获取会话消息"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT message_type, content, timestamp, metadata
                FROM conversation_messages
                WHERE session_id = ?
                ORDER BY timestamp
                LIMIT ?
            """, (session_id, limit))

            messages = []
            for row in cursor.fetchall():
                messages.append({
                    "type": row[0],
                    "content": row[1],
                    "timestamp": row[2],
                    "metadata": json.loads(row[3]) if row[3] else {}
                })

            print(f"[Memory DB] get_session_messages({session_id}): 返回 {len(messages)} 条消息")
            return messages

    def get_recent_sessions(self, user_id: str = "default", limit: int = 10, offset: int = 0) -> List[Dict]:
        """获取最近的对话会话"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT session_id, user_id, title, created_at, updated_at, message_count, metadata
                FROM conversation_sessions
                WHERE user_id = ?
                ORDER BY updated_at DESC
                LIMIT ? OFFSET ?
            """, (user_id, limit, offset))

            sessions = []
            for row in cursor.fetchall():
                sessions.append({
                    "session_id": row[0],
                    "user_id": row[1],
                    "title": row[2],
                    "created_at": row[3],
                    "updated_at": row[4],
                    "message_count": row[5],
                    "metadata": json.loads(row[6]) if row[6] else {}
                })

            return sessions

    def get_sessions_count(self, user_id: str = "default") -> int:
        """获取对话会话总数"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) FROM conversation_sessions WHERE user_id = ?
            """, (user_id,))
            return cursor.fetchone()[0]

    def save_summary(self, session_id: str, summary_text: str, summary_type: str = "session", metadata: Dict = None):
        """保存对话摘要"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO conversation_summaries
                (session_id, summary_text, summary_type, metadata)
                VALUES (?, ?, ?, ?)
            """, (session_id, summary_text, summary_type, json.dumps(metadata or {})))
            conn.commit()

    def get_session_summaries(self, session_id: str) -> List[Dict]:
        """获取会话摘要"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT summary_text, summary_type, created_at, metadata
                FROM conversation_summaries
                WHERE session_id = ?
                ORDER BY created_at
            """, (session_id,))

            summaries = []
            for row in cursor.fetchall():
                summaries.append({
                    "summary_text": row[0],
                    "summary_type": row[1],
                    "created_at": row[2],
                    "metadata": json.loads(row[3]) if row[3] else {}
                })

            return summaries

    def add_knowledge_point(self, session_id: str, knowledge_text: str, importance_score: float = 1.0):
        """添加知识点"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO knowledge_points
                (session_id, knowledge_text, importance_score)
                VALUES (?, ?, ?)
            """, (session_id, knowledge_text, importance_score))
            conn.commit()

    def search_knowledge_points(self, query: str, limit: int = 10) -> List[Dict]:
        """搜索知识点"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT knowledge_text, importance_score, created_at, session_id
                FROM knowledge_points
                WHERE knowledge_text LIKE ?
                ORDER BY importance_score DESC
                LIMIT ?
            """, (f"%{query}%", limit))

            points = []
            for row in cursor.fetchall():
                points.append({
                    "knowledge_text": row[0],
                    "importance_score": row[1],
                    "created_at": row[2],
                    "session_id": row[3]
                })

            return points

    def delete_session(self, session_id: str):
        """删除对话会话及其相关数据"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("DELETE FROM conversation_messages WHERE session_id = ?", (session_id,))
            cursor.execute("DELETE FROM conversation_summaries WHERE session_id = ?", (session_id,))
            cursor.execute("DELETE FROM knowledge_points WHERE session_id = ?", (session_id,))
            cursor.execute("DELETE FROM conversation_sessions WHERE session_id = ?", (session_id,))

            conn.commit()


class LongTermMemoryManager:
    """长期记忆管理器"""

    def __init__(self, llm=None):
        self.db = ConversationMemoryDB()
        self.llm = llm or ChatOpenAI(
            model=settings.model_name,
            temperature=0.3,
            openai_api_key=settings.openai_api_key,
            openai_api_base=settings.openai_base_url
        )

    async def start_conversation(self, user_id: str = "default", title: str = None) -> str:
        """开始新对话"""
        session_id = self.db.create_session(user_id, title)
        return session_id

    async def add_exchange(self, session_id: str, human_message: str, ai_message: str, extract_knowledge: bool = True):
        """添加对话交换"""
        print(f"[Memory] add_exchange 被调用: session_id={session_id}")
        self.db.add_message(session_id, "human", human_message)
        self.db.add_message(session_id, "ai", ai_message)
        print(f"[Memory] 消息已添加到数据库")

        if extract_knowledge:
            await self._extract_knowledge_points(session_id, human_message, ai_message)

    async def _extract_knowledge_points(self, session_id: str, human_msg: str, ai_msg: str):
        """提取重要知识点"""
        try:
            extraction_prompt = f"""
            分析以下对话，提取重要的知识点、用户偏好、关键信息等。
            每行一个知识点，格式：知识点内容（重要性评分0.1-1.0）

            用户问题：{human_msg}
            AI回答：{ai_msg}

            重要知识点：
            """

            response = await self.llm.ainvoke(extraction_prompt)

            for line in response.content.strip().split('\n'):
                if '（' in line and '）' in line:
                    knowledge_text = line.split('（')[0].strip()
                    try:
                        importance = float(line.split('（')[1].split('）')[0])
                    except:
                        importance = 0.5

                    self.db.add_knowledge_point(session_id, knowledge_text, importance)

        except Exception as e:
            print(f"提取知识点失败: {e}")

    async def get_relevant_memory(self, session_id: str, current_query: str, memory_limit: int = 10) -> str:
        """获取相关记忆"""
        try:
            messages = self.db.get_session_messages(session_id, memory_limit)
            knowledge_points = self.db.search_knowledge_points(current_query, 5)

            memory_context = []

            if messages:
                memory_context.append("最近的对话历史：")
                for msg in messages[-6:]:
                    role = "用户" if msg["type"] == "human" else "助手"
                    memory_context.append(f"{role}: {msg['content']}")

            if knowledge_points:
                memory_context.append("\n相关知识点：")
                for point in knowledge_points:
                    memory_context.append(f"- {point['knowledge_text']}")

            return "\n".join(memory_context) if memory_context else ""

        except Exception as e:
            print(f"获取相关记忆失败: {e}")
            return ""

    async def generate_session_summary(self, session_id: str) -> str:
        """生成会话摘要"""
        try:
            messages = self.db.get_session_messages(session_id)

            if len(messages) < 2:
                return ""

            conversation_text = []
            for msg in messages:
                role = "用户" if msg["type"] == "human" else "助手"
                conversation_text.append(f"{role}: {msg['content']}")

            summary_prompt = f"""
            请为以下对话生成一个简洁的摘要，包括主要讨论内容和关键信息：

            {chr(10).join(conversation_text)}

            摘要：
            """

            response = await self.llm.ainvoke(summary_prompt)
            summary = response.content.strip()

            self.db.save_summary(session_id, summary, "session")

            return summary

        except Exception as e:
            print(f"生成会话摘要失败: {e}")
            return ""

    def get_conversation_history(self, session_id: str) -> List[Dict]:
        """获取对话历史"""
        return self.db.get_session_messages(session_id)

    def get_recent_sessions(self, user_id: str = "default", limit: int = 10, offset: int = 0) -> List[Dict]:
        """获取最近的对话会话"""
        return self.db.get_recent_sessions(user_id, limit, offset)

    def clear_session(self, session_id: str):
        """清空指定会话"""
        self.db.delete_session(session_id)


memory_manager = LongTermMemoryManager()