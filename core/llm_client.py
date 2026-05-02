"""
LLM 客户端 - 统一的大模型调用接口
支持 OpenAI 兼容 API，可对接各种国产大模型
"""

import json
import time
import logging
from typing import Any, Optional

import httpx

from config import LLMConfig

logger = logging.getLogger(__name__)


class LLMClient:
    """统一大模型调用客户端"""

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or LLMConfig()
        self.client = httpx.Client(
            base_url=self.config.base_url,
            headers={"Authorization": f"Bearer {self.config.api_key}"},
            timeout=60.0,
        )
        self._request_count = 0
        self._total_tokens = 0

    @property
    def usage_stats(self) -> dict:
        """获取调用统计"""
        return {
            "total_requests": self._request_count,
            "total_tokens": self._total_tokens,
        }

    def chat(
        self,
        messages: list[dict[str, str]],
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> dict[str, Any]:
        """
        发送聊天请求

        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            tools: 可选的工具定义列表
            temperature: 采样温度
            max_tokens: 最大生成 token 数

        Returns:
            模型响应字典
        """
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature or self.config.temperature,
            "max_tokens": max_tokens or self.config.max_tokens,
        }

        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            start_time = time.time()
            response = self.client.post("/chat/completions", json=payload)
            elapsed = time.time() - start_time

            response.raise_for_status()
            result = response.json()

            # 统计
            self._request_count += 1
            usage = result.get("usage", {})
            self._total_tokens += usage.get("total_tokens", 0)

            logger.info(
                f"LLM 请求完成 | 耗时: {elapsed:.2f}s | "
                f"Tokens: {usage.get('total_tokens', 'N/A')}"
            )

            return result

        except httpx.HTTPStatusError as e:
            logger.error(f"LLM API 请求失败: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"LLM 请求异常: {e}")
            raise

    def simple_chat(self, prompt: str, system: str = "") -> str:
        """
        简易聊天接口，直接返回文本内容

        Args:
            prompt: 用户输入
            system: 系统提示词

        Returns:
            模型生成的文本
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        result = self.chat(messages)
        return result["choices"][0]["message"]["content"]

    def chat_with_tools(
        self,
        prompt: str,
        tools: list[dict],
        system: str = "",
    ) -> tuple[str, Optional[list[dict]]]:
        """
        带工具调用的聊天接口

        Args:
            prompt: 用户输入
            tools: 工具定义列表
            system: 系统提示词

        Returns:
            (文本内容, 工具调用列表) 元组
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        result = self.chat(messages, tools=tools)
        message = result["choices"][0]["message"]

        text_content = message.get("content", "") or ""
        tool_calls = message.get("tool_calls")

        return text_content, tool_calls

    def close(self):
        """关闭客户端"""
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
