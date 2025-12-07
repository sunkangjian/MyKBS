"""
联网搜索工具模块

提供 DuckDuckGo 和 Bing 搜索功能，支持网页内容提取。
"""

import re
import asyncio
from typing import List, Dict

import aiohttp


class WebSearchTool:
    """联网搜索工具 - 使用 DuckDuckGo 搜索"""

    def __init__(self):
        self.search_url = "https://html.duckduckgo.com/html/"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    async def search(self, query: str, max_results: int = 5) -> List[Dict[str, str]]:
        """
        执行网络搜索

        Args:
            query: 搜索查询
            max_results: 最大结果数量

        Returns:
            搜索结果列表，每个结果包含 title, url, snippet
        """
        results = []

        try:
            async with aiohttp.ClientSession() as session:
                # DuckDuckGo HTML 搜索
                async with session.post(
                    self.search_url,
                    data={"q": query, "b": ""},
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 200:
                        html = await response.text()
                        results = self._parse_duckduckgo_html(html, max_results)
        except asyncio.TimeoutError:
            print(f"[WebSearch] 搜索超时: {query}")
        except Exception as e:
            print(f"[WebSearch] 搜索失败: {e}")

        # 如果 DuckDuckGo 失败，尝试备用搜索
        if not results:
            results = await self._fallback_search(query, max_results)

        return results

    def _parse_duckduckgo_html(self, html: str, max_results: int) -> List[Dict[str, str]]:
        """解析 DuckDuckGo HTML 搜索结果"""
        results = []

        # 使用正则表达式提取搜索结果
        # DuckDuckGo HTML 版本的结果结构
        result_pattern = re.compile(
            r'<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>.*?'
            r'<a[^>]+class="result__snippet"[^>]*>([^<]+)</a>',
            re.DOTALL
        )

        # 备用模式 - 更宽松的匹配
        alt_pattern = re.compile(
            r'<a[^>]+rel="nofollow"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>',
            re.DOTALL
        )

        matches = result_pattern.findall(html)

        if not matches:
            # 尝试备用模式
            matches = alt_pattern.findall(html)
            for url, title in matches[:max_results]:
                if url.startswith('http') and not 'duckduckgo.com' in url:
                    results.append({
                        "title": self._clean_text(title),
                        "url": url,
                        "snippet": ""
                    })
        else:
            for url, title, snippet in matches[:max_results]:
                if url.startswith('http'):
                    results.append({
                        "title": self._clean_text(title),
                        "url": url,
                        "snippet": self._clean_text(snippet)
                    })

        return results

    async def _fallback_search(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """备用搜索方法 - 使用 Bing"""
        results = []

        try:
            async with aiohttp.ClientSession() as session:
                search_url = f"https://www.bing.com/search?q={aiohttp.helpers.quote(query)}"
                async with session.get(
                    search_url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 200:
                        html = await response.text()
                        # 简单解析 Bing 结果
                        pattern = re.compile(
                            r'<h2><a[^>]+href="([^"]+)"[^>]*>([^<]+)</a></h2>',
                            re.DOTALL
                        )
                        matches = pattern.findall(html)
                        for url, title in matches[:max_results]:
                            if url.startswith('http') and 'bing.com' not in url:
                                results.append({
                                    "title": self._clean_text(title),
                                    "url": url,
                                    "snippet": ""
                                })
        except Exception as e:
            print(f"[WebSearch] 备用搜索失败: {e}")

        return results

    def _clean_text(self, text: str) -> str:
        """清理文本中的 HTML 标签和多余空白"""
        # 移除 HTML 标签
        text = re.sub(r'<[^>]+>', '', text)
        # 解码 HTML 实体
        text = text.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
        text = text.replace('&quot;', '"').replace('&#39;', "'").replace('&nbsp;', ' ')
        # 清理空白
        text = ' '.join(text.split())
        return text.strip()

    async def fetch_page_content(self, url: str, max_length: int = 2000) -> str:
        """
        获取网页内容摘要

        Args:
            url: 网页 URL
            max_length: 最大内容长度

        Returns:
            网页内容摘要
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=8)
                ) as response:
                    if response.status == 200:
                        html = await response.text()
                        # 提取正文内容
                        content = self._extract_content(html)
                        if len(content) > max_length:
                            content = content[:max_length] + "..."
                        return content
        except Exception as e:
            print(f"[WebSearch] 获取页面内容失败 {url}: {e}")

        return ""

    def _extract_content(self, html: str) -> str:
        """从 HTML 中提取主要文本内容"""
        # 移除 script 和 style 标签
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<nav[^>]*>.*?</nav>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<header[^>]*>.*?</header>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<footer[^>]*>.*?</footer>', '', html, flags=re.DOTALL | re.IGNORECASE)

        # 尝试提取 article 或 main 标签内容
        article_match = re.search(r'<article[^>]*>(.*?)</article>', html, re.DOTALL | re.IGNORECASE)
        main_match = re.search(r'<main[^>]*>(.*?)</main>', html, re.DOTALL | re.IGNORECASE)

        if article_match:
            html = article_match.group(1)
        elif main_match:
            html = main_match.group(1)

        # 移除所有 HTML 标签
        text = re.sub(r'<[^>]+>', ' ', html)
        # 清理空白
        text = ' '.join(text.split())
        return self._clean_text(text)


# 创建全局实例，方便直接导入使用
web_search_tool = WebSearchTool()
