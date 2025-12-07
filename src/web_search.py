"""
联网搜索工具模块

提供多种搜索引擎支持：
- Bing（主要）
- DuckDuckGo（备用）
- 搜狗（备用）

支持 HTTP 代理配置。
"""

import re
import asyncio
import os
from typing import List, Dict, Optional
from urllib.parse import quote, urlencode

import aiohttp


class WebSearchTool:
    """联网搜索工具 - 支持多搜索引擎和代理"""

    def __init__(self, proxy: Optional[str] = None):
        """
        初始化搜索工具

        Args:
            proxy: HTTP 代理地址，如 "http://127.0.0.1:7890"
                   也可通过环境变量 HTTP_PROXY 或 HTTPS_PROXY 设置
        """
        self.proxy = proxy or os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        self.timeout = aiohttp.ClientTimeout(total=15)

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

        # 搜索引擎列表（按优先级排序）
        search_methods = [
            ("Bing", self._search_bing),
            ("Sogou", self._search_sogou),
            ("DuckDuckGo", self._search_duckduckgo),
        ]

        for engine_name, search_func in search_methods:
            try:
                results = await search_func(query, max_results)
                if results:
                    print(f"[WebSearch] {engine_name} 搜索成功，找到 {len(results)} 个结果")
                    return results
            except Exception as e:
                print(f"[WebSearch] {engine_name} 搜索失败: {e}")
                continue

        print(f"[WebSearch] 所有搜索引擎均失败")
        return results

    def _get_connector(self) -> aiohttp.TCPConnector:
        """获取连接器"""
        return aiohttp.TCPConnector(ssl=False)

    async def _search_bing(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """Bing 搜索"""
        results = []
        search_url = f"https://www.bing.com/search?{urlencode({'q': query, 'ensearch': '0'})}"

        connector = self._get_connector()
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.get(
                search_url,
                headers=self.headers,
                timeout=self.timeout,
                proxy=self.proxy
            ) as response:
                if response.status == 200:
                    html = await response.text()
                    results = self._parse_bing_html(html, max_results)

        return results

    def _parse_bing_html(self, html: str, max_results: int) -> List[Dict[str, str]]:
        """解析 Bing 搜索结果"""
        results = []

        # Bing 搜索结果的多种模式
        patterns = [
            # 模式1: 标准结果
            re.compile(
                r'<li class="b_algo"[^>]*>.*?<h2><a[^>]+href="([^"]+)"[^>]*>(.*?)</a></h2>.*?<p[^>]*>(.*?)</p>',
                re.DOTALL
            ),
            # 模式2: 简化匹配
            re.compile(
                r'<h2><a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a></h2>.*?<p>(.*?)</p>',
                re.DOTALL
            ),
            # 模式3: 更宽松
            re.compile(
                r'<a[^>]+href="(https?://(?!www\.bing\.com)[^"]+)"[^>]*class="[^"]*tilk[^"]*"[^>]*>(.*?)</a>',
                re.DOTALL
            ),
        ]

        for pattern in patterns:
            matches = pattern.findall(html)
            if matches:
                for match in matches[:max_results]:
                    if len(match) >= 2:
                        url = match[0]
                        title = self._clean_text(match[1])
                        snippet = self._clean_text(match[2]) if len(match) > 2 else ""

                        if url.startswith('http') and 'bing.com' not in url and 'microsoft.com' not in url:
                            results.append({
                                "title": title,
                                "url": url,
                                "snippet": snippet
                            })

                if results:
                    break

        return results[:max_results]

    async def _search_sogou(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """搜狗搜索"""
        results = []
        search_url = f"https://www.sogou.com/web?{urlencode({'query': query})}"

        connector = self._get_connector()
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.get(
                search_url,
                headers=self.headers,
                timeout=self.timeout,
                proxy=self.proxy
            ) as response:
                if response.status == 200:
                    html = await response.text()
                    results = self._parse_sogou_html(html, max_results)

        return results

    def _parse_sogou_html(self, html: str, max_results: int) -> List[Dict[str, str]]:
        """解析搜狗搜索结果"""
        results = []

        # 搜狗搜索结果模式
        patterns = [
            re.compile(
                r'<h3[^>]*class="[^"]*vr-title[^"]*"[^>]*>.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?</h3>.*?<p[^>]*class="[^"]*str-text[^"]*"[^>]*>(.*?)</p>',
                re.DOTALL
            ),
            re.compile(
                r'<a[^>]+href="(https?://[^"]+)"[^>]*id="[^"]*"[^>]*>(.*?)</a>',
                re.DOTALL
            ),
        ]

        for pattern in patterns:
            matches = pattern.findall(html)
            if matches:
                for match in matches[:max_results]:
                    if len(match) >= 2:
                        url = match[0]
                        title = self._clean_text(match[1])
                        snippet = self._clean_text(match[2]) if len(match) > 2 else ""

                        if url.startswith('http') and 'sogou.com' not in url:
                            results.append({
                                "title": title,
                                "url": url,
                                "snippet": snippet
                            })

                if results:
                    break

        return results[:max_results]

    async def _search_duckduckgo(self, query: str, max_results: int) -> List[Dict[str, str]]:
        """DuckDuckGo 搜索"""
        results = []
        search_url = "https://html.duckduckgo.com/html/"

        connector = self._get_connector()
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.post(
                search_url,
                data={"q": query, "b": ""},
                headers=self.headers,
                timeout=self.timeout,
                proxy=self.proxy
            ) as response:
                if response.status == 200:
                    html = await response.text()
                    results = self._parse_duckduckgo_html(html, max_results)

        return results

    def _parse_duckduckgo_html(self, html: str, max_results: int) -> List[Dict[str, str]]:
        """解析 DuckDuckGo HTML 搜索结果"""
        results = []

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
                if url.startswith('http') and 'duckduckgo.com' not in url:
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
            connector = self._get_connector()
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(
                    url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                    proxy=self.proxy,
                    allow_redirects=True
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
        html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)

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
