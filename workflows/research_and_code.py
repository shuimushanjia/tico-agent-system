"""
ResearchAndCodeWorkflow - 研究与编码工作流
典型的多 Agent 协作流程: 研究 → 编码 → 审查
"""

import time
import logging
from typing import Any, Optional

from core.orchestrator import Orchestrator
from config import SystemConfig

logger = logging.getLogger(__name__)


class ResearchAndCodeWorkflow:
    """
    研究与编码工作流

    流程:
    1. ResearcherAgent 研究主题，收集资料
    2. PlannerAgent 制定编码计划
    3. CoderAgent 根据研究结果编写代码
    4. ReviewerAgent 审查代码质量
    5. (可选) CoderAgent 根据审查意见修改代码
    """

    def __init__(self, orchestrator: Optional[Orchestrator] = None):
        self.orchestrator = orchestrator or Orchestrator()
        self._execution_log: list[dict] = []

    async def execute(
        self,
        task: str,
        language: str = "python",
        auto_fix: bool = True,
        min_review_score: int = 80,
    ) -> dict[str, Any]:
        """
        执行完整工作流

        Args:
            task: 任务描述
            language: 编程语言
            auto_fix: 是否自动修复审查问题
            min_review_score: 最低审查分数

        Returns:
            工作流执行结果
        """
        start_time = time.time()
        logger.info(f"工作流启动: {task}")

        # Step 1: 研究
        logger.info("--- Step 1: 信息研究 ---")
        research_result = await self.orchestrator.researcher.run(
            task, depth="standard", context=f"目标语言: {language}"
        )
        self._execution_log.append({
            "step": "research",
            "status": research_result.get("status"),
            "time": time.time() - start_time,
        })

        # Step 2: 编码
        logger.info("--- Step 2: 代码生成 ---")
        research_context = ""
        if research_result.get("status") == "success":
            findings = research_result.get("findings", [])
            research_context = str(findings)[:2000]

        code_result = await self.orchestrator.coder.run(
            task,
            type="create",
            language=language,
            context=research_context,
        )
        self._execution_log.append({
            "step": "code",
            "status": code_result.get("status"),
            "time": time.time() - start_time,
        })

        # Step 3: 审查
        logger.info("--- Step 3: 代码审查 ---")
        generated_code = ""
        if code_result.get("status") == "success":
            code_data = code_result.get("code_result", {})
            files = code_data.get("files", [])
            if files:
                generated_code = files[0].get("content", "")

        review_result = None
        if generated_code:
            review_result = await self.orchestrator.reviewer.run(
                "审查生成的代码",
                code=generated_code,
                language=language,
                type="full",
            )
            self._execution_log.append({
                "step": "review",
                "status": review_result.get("status"),
                "time": time.time() - start_time,
            })

        # Step 4: (可选) 自动修复
        fix_result = None
        if (
            auto_fix
            and review_result
            and review_result.get("status") == "success"
        ):
            review_data = review_result.get("review", {})
            score = review_data.get("overall_score", 0)

            if score < min_review_score and generated_code:
                logger.info(f"审查评分 {score} < {min_review_score}，执行自动修复")
                fix_result = await self.orchestrator.coder.run(
                    f"根据代码审查意见修复问题，目标评分 {min_review_score}+",
                    type="debug",
                    language=language,
                    existing_code=generated_code,
                    context=str(review_data),
                )
                self._execution_log.append({
                    "step": "fix",
                    "status": fix_result.get("status"),
                    "time": time.time() - start_time,
                })

        # 汇总结果
        elapsed = time.time() - start_time
        result = {
            "status": "success",
            "task": task,
            "language": language,
            "steps": {
                "research": research_result,
                "code": code_result,
                "review": review_result,
                "fix": fix_result,
            },
            "execution_log": self._execution_log,
            "total_time": elapsed,
            "llm_usage": self.orchestrator.llm.usage_stats,
        }

        logger.info(f"工作流完成 | 耗时: {elapsed:.2f}s")
        return result
