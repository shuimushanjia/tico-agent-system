"""
PlannerAgent - 规划 Agent
负责将复杂任务分解为可执行的子任务序列
"""

import json
import logging
from typing import Any, Optional

from .base_agent import BaseAgent
from core.llm_client import LLMClient
from core.memory import Memory
from tools import ToolRegistry
from config import SystemConfig

logger = logging.getLogger(__name__)


class PlannerAgent(BaseAgent):
    """
    规划 Agent

    能力：
    - 将复杂任务分解为有序子任务
    - 为每个子任务分配合适的执行 Agent
    - 识别子任务间的依赖关系
    - 动态调整计划（基于执行反馈）
    """

    def __init__(
        self,
        llm: Optional[LLMClient] = None,
        memory: Optional[Memory] = None,
        tools: Optional[ToolRegistry] = None,
        config: Optional[SystemConfig] = None,
    ):
        super().__init__(
            name="PlannerAgent",
            role="任务规划师 - 将复杂任务分解为可执行的子任务序列",
            llm=llm,
            memory=memory,
            tools=tools,
            config=config,
        )

    def get_system_prompt(self) -> str:
        return """你是一个任务规划专家。你的职责是将用户给出的复杂任务分解为清晰的、可执行的子任务序列。

输出格式要求（严格 JSON）：
```json
{
  "task_analysis": "任务分析说明",
  "subtasks": [
    {
      "id": 1,
      "name": "子任务名称",
      "description": "子任务详细描述",
      "agent": "researcher/coder/reviewer",
      "dependencies": [],
      "priority": "high/medium/low"
    }
  ],
  "execution_order": [1, 2, 3],
  "estimated_steps": 5
}
```

规划原则：
1. 每个子任务应该是原子性的，不可再分
2. 明确子任务间的依赖关系
3. 根据任务性质分配最合适的 Agent
4. 优先级排序：影响后续任务的子任务优先级更高
5. 预估总步骤数"""

    async def execute(self, task: str, **kwargs) -> dict[str, Any]:
        """
        执行任务规划

        Args:
            task: 用户任务描述

        Returns:
            包含子任务列表的规划结果
        """
        self._log_action("plan_start", f"开始规划任务: {task}")

        # 阶段1: 分析任务
        analysis = self.think(
            f"请分析以下任务并制定执行计划:\n\n{task}",
            context=kwargs.get("context", ""),
        )

        # 阶段2: 解析规划结果
        plan = self._parse_plan(analysis)

        # 阶段3: 将规划结果存入长期记忆
        self.memory.add_long_term(
            key=f"plan:{task[:50]}",
            value=plan,
            source="planner",
        )

        self._log_action("plan_complete", f"规划完成，共 {len(plan.get('subtasks', []))} 个子任务")

        return {
            "status": "success",
            "agent": self.name,
            "plan": plan,
            "raw_analysis": analysis,
        }

    def _parse_plan(self, analysis: str) -> dict:
        """
        解析 LLM 输出为结构化规划

        Args:
            analysis: LLM 的原始输出

        Returns:
            结构化的任务规划
        """
        # 尝试从输出中提取 JSON
        try:
            # 查找 JSON 块
            if "```json" in analysis:
                json_str = analysis.split("```json")[1].split("```")[0].strip()
            elif "```" in analysis:
                json_str = analysis.split("```")[1].split("```")[0].strip()
            elif "{" in analysis:
                start = analysis.index("{")
                end = analysis.rindex("}") + 1
                json_str = analysis[start:end]
            else:
                json_str = analysis

            plan = json.loads(json_str)

            # 验证必要字段
            if "subtasks" not in plan:
                plan["subtasks"] = []
            if "execution_order" not in plan:
                plan["execution_order"] = list(range(1, len(plan["subtasks"]) + 1))

            return plan

        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"规划结果解析失败，返回原始文本: {e}")
            return {
                "task_analysis": analysis,
                "subtasks": [],
                "execution_order": [],
                "parse_error": str(e),
            }

    async def replan(
        self,
        original_task: str,
        completed_steps: list[dict],
        failed_step: Optional[dict] = None,
        feedback: str = "",
    ) -> dict[str, Any]:
        """
        基于执行反馈重新规划

        Args:
            original_task: 原始任务
            completed_steps: 已完成的步骤
            failed_step: 失败的步骤
            feedback: 执行反馈

        Returns:
            更新后的规划
        """
        self._log_action("replan", "根据反馈重新规划")

        context = f"原始任务: {original_task}\n"
        context += f"已完成步骤: {json.dumps(completed_steps, ensure_ascii=False)}\n"
        if failed_step:
            context += f"失败步骤: {json.dumps(failed_step, ensure_ascii=False)}\n"
        if feedback:
            context += f"执行反馈: {feedback}\n"

        new_plan = self.think(
            "基于以上执行情况，请重新调整任务计划。保留已完成的步骤，修正失败的部分，补充必要的新步骤。",
            context=context,
        )

        plan = self._parse_plan(new_plan)
        return {
            "status": "success",
            "agent": self.name,
            "plan": plan,
            "replanned": True,
        }
