"""
Orchestrator - 多 Agent 编排器
负责任务分发、Agent 调度与结果聚合
"""

import json
import time
import logging
from typing import Any, Optional

from agents import PlannerAgent, ResearcherAgent, CoderAgent, ReviewerAgent
from core.llm_client import LLMClient
from core.memory import Memory
from tools import ToolRegistry
from config import SystemConfig

logger = logging.getLogger(__name__)


class Orchestrator:
    """
    多 Agent 编排器

    工作流：
    1. 接收用户任务
    2. PlannerAgent 分解任务
    3. 按依赖关系调度 Agent 执行
    4. 聚合结果并返回

    支持模式：
    - sequential: 顺序执行
    - parallel: 并行执行（无依赖子任务）
    - interactive: 交互模式（每步确认）
    """

    def __init__(self, config: Optional[SystemConfig] = None):
        self.config = config or SystemConfig()

        # 共享资源
        self.llm = LLMClient(self.config.llm)
        self.memory = Memory(self.config.memory)
        self.tools = self._init_tools()

        # 初始化各 Agent
        self.planner = PlannerAgent(
            llm=self.llm, memory=self.memory,
            tools=self.tools, config=self.config,
        )
        self.researcher = ResearcherAgent(
            llm=self.llm, memory=self.memory,
            tools=self.tools, config=self.config,
        )
        self.coder = CoderAgent(
            llm=self.llm, memory=self.memory,
            tools=self.tools, config=self.config,
        )
        self.reviewer = ReviewerAgent(
            llm=self.llm, memory=self.memory,
            tools=self.tools, config=self.config,
        )

        # Agent 注册表
        self._agent_map = {
            "planner": self.planner,
            "researcher": self.researcher,
            "coder": self.coder,
            "reviewer": self.reviewer,
        }

        # 执行历史
        self._history: list[dict] = []
        self._start_time: Optional[float] = None

    def _init_tools(self) -> ToolRegistry:
        """初始化工具注册中心"""
        from tools.search_tool import WebSearchTool
        from tools.code_tool import CodeExecutionTool
        from tools.file_tool import FileReadTool, FileWriteTool

        registry = ToolRegistry()
        registry.register(WebSearchTool())
        registry.register(CodeExecutionTool())
        registry.register(FileReadTool())
        registry.register(FileWriteTool())
        return registry

    async def run(
        self,
        task: str,
        mode: str = "sequential",
        context: str = "",
    ) -> dict[str, Any]:
        """
        运行完整工作流

        Args:
            task: 用户任务描述
            mode: 执行模式 (sequential/parallel/interactive)
            context: 额外上下文

        Returns:
            完整执行结果
        """
        self._start_time = time.time()
        logger.info(f"编排器启动 | 任务: {task[:100]} | 模式: {mode}")

        # 阶段1: 任务规划
        logger.info("=== 阶段1: 任务规划 ===")
        plan_result = await self.planner.run(task, context=context)
        if plan_result.get("status") != "success":
            return self._build_result("failed", "任务规划失败", plan_result)

        plan = plan_result.get("plan", {})
        subtasks = plan.get("subtasks", [])
        execution_order = plan.get("execution_order", [])

        logger.info(f"规划完成: {len(subtasks)} 个子任务")

        # 阶段2: 执行子任务
        logger.info("=== 阶段2: 执行子任务 ===")
        step_results = []
        completed_ids = set()

        for step_id in execution_order:
            subtask = next((s for s in subtasks if s.get("id") == step_id), None)
            if not subtask:
                continue

            # 检查依赖
            deps = subtask.get("dependencies", [])
            if not all(d in completed_ids for d in deps):
                logger.warning(f"子任务 {step_id} 依赖未满足，跳过")
                continue

            # 分配 Agent 执行
            agent_name = subtask.get("agent", "researcher")
            agent = self._agent_map.get(agent_name, self.researcher)

            logger.info(f"执行子任务 [{step_id}] {subtask.get('name', '')} → {agent.name}")

            # 构建执行上下文
            step_context = self._build_step_context(subtask, step_results, context)

            try:
                result = await agent.run(
                    subtask.get("description", subtask.get("name", "")),
                    context=step_context,
                )
                step_results.append({
                    "subtask_id": step_id,
                    "subtask_name": subtask.get("name", ""),
                    "agent": agent_name,
                    "result": result,
                })
                completed_ids.add(step_id)

            except Exception as e:
                logger.error(f"子任务 {step_id} 执行失败: {e}")
                step_results.append({
                    "subtask_id": step_id,
                    "subtask_name": subtask.get("name", ""),
                    "agent": agent_name,
                    "result": {"status": "failed", "error": str(e)},
                })

        # 阶段3: 结果聚合
        logger.info("=== 阶段3: 结果聚合 ===")
        summary = self._aggregate_results(task, step_results)

        elapsed = time.time() - self._start_time if self._start_time else 0
        logger.info(f"编排器完成 | 耗时: {elapsed:.2f}s")

        return self._build_result("success", "任务完成", {
            "plan": plan,
            "step_results": step_results,
            "summary": summary,
            "elapsed_time": elapsed,
            "llm_usage": self.llm.usage_stats,
        })

    def _build_step_context(
        self,
        subtask: dict,
        previous_results: list[dict],
        global_context: str,
    ) -> str:
        """构建子任务执行上下文"""
        context_parts = []

        if global_context:
            context_parts.append(f"全局上下文: {global_context}")

        for prev in previous_results:
            result = prev.get("result", {})
            context_parts.append(
                f"[步骤{prev['subtask_id']} {prev['subtask_name']}] "
                f"状态: {result.get('status', 'unknown')}"
            )

        return "\n".join(context_parts)

    def _aggregate_results(self, task: str, step_results: list[dict]) -> dict:
        """聚合执行结果"""
        success_count = sum(
            1 for r in step_results
            if r.get("result", {}).get("status") == "success"
        )
        failed_count = len(step_results) - success_count

        return {
            "task": task,
            "total_steps": len(step_results),
            "success_steps": success_count,
            "failed_steps": failed_count,
            "success_rate": f"{success_count / len(step_results) * 100:.1f}%"
            if step_results else "N/A",
        }

    def _build_result(
        self, status: str, message: str, data: Any
    ) -> dict[str, Any]:
        """构建标准结果"""
        return {
            "status": status,
            "message": message,
            "data": data,
            "timestamp": time.time(),
        }

    async def quick_chat(self, message: str) -> str:
        """
        快速对话模式

        Args:
            message: 用户消息

        Returns:
            AI 回复
        """
        return self.llm.simple_chat(
            message,
            system="你是一个智能助手，可以帮助用户完成各种任务。请简洁准确地回答。",
        )

    def get_status(self) -> dict:
        """获取编排器状态"""
        return {
            "agents": {name: agent.info() for name, agent in self._agent_map.items()},
            "tools": self.tools.call_stats(),
            "memory": self.memory.summary(),
            "llm_usage": self.llm.usage_stats,
        }
