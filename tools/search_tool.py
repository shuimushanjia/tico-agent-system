"""
WebSearchTool - 网页搜索工具
支持多搜索引擎与结果格式化
"""

import json
import logging
from typing import Any, Optional

import httpx

from .base_tool import BaseTool

logger = logging.getLogger(__name__)


class WebSearchTool(BaseTool):
    """
    网页搜索工具

    支持通过 SerpAPI / Bing API / 自定义搜索服务进行网页搜索
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        engine: str = "serpapi",
        base_url: str = "https://serpapi.com/search",
    ):
        super().__init__(
            name="web_search",
            description="搜索互联网获取信息，支持多关键词查询",
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词",
                    },
                    "num_results": {
                        "type": "integer",
                        "description": "返回结果数量，默认5",
                        "default": 5,
                    },
                    "language": {
                        "type": "string",
                        "description": "搜索语言，如 zh-CN, en-US",
                        "default": "zh-CN",
                    },
                },
                "required": ["query"],
            },
        )
        self.api_key = api_key
        self.engine = engine
        self.base_url = base_url

    def execute(self, **kwargs) -> dict[str, Any]:
        """
        执行搜索

        Args:
            query: 搜索关键词
            num_results: 返回结果数量
            language: 搜索语言

        Returns:
            搜索结果字典
        """
        query = kwargs.get("query", "")
        num_results = kwargs.get("num_results", 5)
        language = kwargs.get("language", "zh-CN")

        if not query:
            raise ValueError("搜索关键词不能为空")

        # 如果没有 API Key，返回模拟结果
        if not self.api_key:
            return self._mock_search(query, num_results)

        try:
            params = {
                "q": query,
                "api_key": self.api_key,
                "engine": self.engine,
                "num": num_results,
                "hl": language,
            }

            with httpx.Client(timeout=30.0) as client:
                response = client.get(self.base_url, params=params)
                response.raise_for_status()
                data = response.json()

            # 格式化搜索结果
            results = []
            organic = data.get("organic_results", [])
            for item in organic[:num_results]:
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                })

            return {
                "query": query,
                "results": results,
                "total": len(results),
            }

        except Exception as e:
            logger.error(f"搜索请求失败: {e}")
            return self._mock_search(query, num_results)

    def _mock_search(self, query: str, num: int) -> dict[str, Any]:
        """模拟搜索结果（无 API Key 时使用）"""
        return {
            "query": query,
            "results": [
                {
                    "title": f"搜索结果 {i+1}: {query} 相关信息",
                    "url": f"https://example.com/result/{i+1}",
                    "snippet": f"关于 '{query}' 的第 {i+1} 条搜索结果摘要。这是模拟数据，请配置 SerpAPI Key 获取真实搜索结果。",
                }
                for i in range(num)
            ],
            "total": num,
            "mock": True,
        }
