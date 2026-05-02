"""
BaseTool - 工具基类与注册中心
定义工具标准接口与统一管理
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


class BaseTool(ABC):
    """
    工具基类

    每个 Tool 都具备：
    - 名称与描述
    - 参数 Schema
    - 执行方法
    - 结果格式化
    """

    def __init__(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
    ):
        self.name = name
        self.description = description
        self.parameters = parameters  # JSON Schema 格式
        self._call_count = 0

    @property
    def call_count(self) -> int:
        return self._call_count

    def get_openai_tool_schema(self) -> dict:
        """获取 OpenAI Function Calling 格式的工具定义"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    @abstractmethod
    def execute(self, **kwargs) -> Any:
        """
        执行工具逻辑（子类必须实现）

        Args:
            **kwargs: 工具参数

        Returns:
            工具执行结果
        """
        pass

    def safe_execute(self, **kwargs) -> dict[str, Any]:
        """
        安全执行（带异常捕获）

        Returns:
            包含 success/error 字段的结果字典
        """
        self._call_count += 1
        try:
            result = self.execute(**kwargs)
            return {"success": True, "data": result, "tool": self.name}
        except Exception as e:
            logger.error(f"工具 {self.name} 执行失败: {e}")
            return {"success": False, "error": str(e), "tool": self.name}

    def __repr__(self) -> str:
        return f"Tool(name={self.name}, calls={self._call_count})"


class ToolRegistry:
    """
    工具注册中心

    统一管理所有可用工具，支持：
    - 注册/注销工具
    - 按名称查询
    - 批量获取 OpenAI Schema
    - 工具调用统计
    """

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> "ToolRegistry":
        """
        注册工具

        Args:
            tool: 工具实例

        Returns:
            self（支持链式调用）
        """
        self._tools[tool.name] = tool
        logger.debug(f"工具已注册: {tool.name}")
        return self

    def unregister(self, name: str) -> bool:
        """
        注销工具

        Args:
            name: 工具名称

        Returns:
            是否成功注销
        """
        if name in self._tools:
            del self._tools[name]
            logger.debug(f"工具已注销: {name}")
            return True
        return False

    def get(self, name: str) -> Optional[BaseTool]:
        """获取工具实例"""
        return self._tools.get(name)

    def has(self, name: str) -> bool:
        """检查工具是否存在"""
        return name in self._tools

    def list_tools(self) -> list[str]:
        """列出所有已注册工具名称"""
        return list(self._tools.keys())

    def get_openai_schemas(self) -> list[dict]:
        """获取所有工具的 OpenAI Schema"""
        return [tool.get_openai_tool_schema() for tool in self._tools.values()]

    def call_stats(self) -> dict[str, int]:
        """获取所有工具的调用统计"""
        return {name: tool.call_count for name, tool in self._tools.items()}

    def __len__(self) -> int:
        return len(self._tools)

    def __repr__(self) -> str:
        return f"ToolRegistry(tools={self.list_tools()})"
