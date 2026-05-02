"""
BaseAgent - 所有 Agent 的基类
定义 Agent 的标准接口与通用行为
"""

import time
import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

from core.llm_client import LLMClient
from core.memory import Memory
from tools import ToolRegistry
from config import SystemConfig

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Agent 基类

    每个 Agent 都具备：
    - 角色身份（name + role）
    - LLM 调用能力
    - 记忆系统
    - 工具调用能力
    - 执行状态追踪
    """

    def __init__(
        self,
        name: str,
        role: str,
        llm: Optional[LLMClient] = None,
        memory: Optional[Memory] = None,
        tools: Optional[ToolRegistry] = None,
        config: Optional[SystemConfig] = None,
    ):
        self.name = name
        self.role = role
        self.llm = llm or LLMClient()
        self.memory = memory or Memory()
        self.tools = tools or ToolRegistry()
        self.config = config or SystemConfig()

        # 执行状态
        self._status = "idle"  # idle / running / success / failed
        self._execution_log: list[dict[str, Any]] = []
        self._start_time: Optional[float] = None

    @property
    def status(self) -> str:
        return self._status

    @property
    def execution_log(self) -> list[dict[str, Any]]:
        return self._execution_log

    @property
    def elapsed_time(self) -> Optional[float]:
        """已执行时间（秒）"""
        if self._start_time is None:
            return None
        return time.time() - self._start_time

    def _log_action(self, action: str, detail: str = "", data: Any = None):
        """记录执行动作"""
        entry = {
            "timestamp": time.time(),
            "agent": self.name,
            "action": action,
            "detail": detail,
        }
        if data is not None:
            entry["data"] = data
        self._execution_log.append(entry)
        if self.config.agent.verbose:
            logger.info(f"[{self.name}] {action}: {detail}")

    def get_system_prompt(self) -> str:
        """获取系统提示词，子类可覆盖"""
        return f"你是{self.name}，角色是{self.role}。请按照角色要求完成任务。"

    def think(self, prompt: str, context: Optional[str] = None) -> str:
        """
        思考：调用 LLM 进行推理

        Args:
            prompt: 当前需要思考的问题
            context: 额外上下文

        Returns:
            LLM 的推理结果
        """
        self._log_action("think", prompt[:100])

        # 构建消息
        messages = [{"role": "system", "content": self.get_system_prompt()}]

        # 加入记忆上下文
        history = self.memory.get_short_term_messages(limit=10)
        messages.extend(history)

        # 加入当前问题
        user_content = prompt
        if context:
            user_content = f"上下文:\n{context}\n\n问题:\n{prompt}"
        messages.append({"role": "user", "content": user_content})

        # 调用 LLM
        result = self.llm.chat(messages)
        response = result["choices"][0]["message"]["content"]

        # 存入记忆
        self.memory.add_short_term("user", prompt)
        self.memory.add_short_term("assistant", response)

        return response

    def use_tool(self, tool_name: str, **kwargs) -> Any:
        """
        使用工具

        Args:
            tool_name: 工具名称
            **kwargs: 工具参数

        Returns:
            工具执行结果
        """
        self._log_action("use_tool", f"调用工具: {tool_name}", kwargs)

        tool = self.tools.get(tool_name)
        if tool is None:
            error_msg = f"工具 '{tool_name}' 不存在"
            self._log_action("tool_error", error_msg)
            raise ValueError(error_msg)

        result = tool.execute(**kwargs)
        self._log_action("tool_result", f"工具 {tool_name} 执行完成", result)
        return result

    @abstractmethod
    async def execute(self, task: str, **kwargs) -> dict[str, Any]:
        """
        执行任务（子类必须实现）

        Args:
            task: 任务描述
            **kwargs: 额外参数

        Returns:
            执行结果字典
        """
        pass

    async def run(self, task: str, **kwargs) -> dict[str, Any]:
        """
        运行 Agent（统一入口，包含状态管理与重试）

        Args:
            task: 任务描述
            **kwargs: 额外参数

        Returns:
            执行结果字典
        """
        self._status = "running"
        self._start_time = time.time()
        self._log_action("start", f"开始执行任务: {task[:100]}")

        retries = 0
        last_error = None

        while retries < self.config.agent.max_retries:
            try:
                result = await self.execute(task, **kwargs)
                self._status = "success"
                self._log_action("complete", f"任务完成，耗时 {self.elapsed_time:.2f}s")
                return result
            except Exception as e:
                retries += 1
                last_error = e
                self._log_action("retry", f"第 {retries} 次重试，错误: {str(e)[:100]}")
                if retries < self.config.agent.max_retries:
                    time.sleep(self.config.agent.retry_delay)

        self._status = "failed"
        self._log_action("failed", f"任务失败: {str(last_error)[:200]}")
        return {
            "status": "failed",
            "error": str(last_error),
            "agent": self.name,
            "retries": retries,
        }

    def reset(self):
        """重置 Agent 状态"""
        self._status = "idle"
        self._execution_log.clear()
        self._start_time = None
        self.memory.clear_short_term()

    def info(self) -> dict:
        """返回 Agent 信息"""
        return {
            "name": self.name,
            "role": self.role,
            "status": self._status,
            "elapsed_time": self.elapsed_time,
            "actions_count": len(self._execution_log),
            "memory": self.memory.summary(),
        }
