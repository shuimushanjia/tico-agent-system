"""
ReviewerAgent - 审查 Agent
负责代码审查、质量评估与改进建议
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


class ReviewerAgent(BaseAgent):
    """
    审查 Agent

    能力：
    - 代码质量审查（风格、安全、性能、可维护性）
    - 逻辑正确性验证
    - 最佳实践检查
    - 改进建议生成
    """

    def __init__(
        self,
        llm: Optional[LLMClient] = None,
        memory: Optional[Memory] = None,
        tools: Optional[ToolRegistry] = None,
        config: Optional[SystemConfig] = None,
    ):
        super().__init__(
            name="ReviewerAgent",
            role="质量审查员 - 审查代码质量与逻辑正确性",
            llm=llm,
            memory=memory,
            tools=tools,
            config=config,
        )

    def get_system_prompt(self) -> str:
        return """你是一个严格但公正的代码审查专家。你的职责是审查代码的质量、安全性和可维护性。

审查维度：
1. **正确性**: 逻辑是否正确，是否有潜在 Bug
2. **安全性**: 是否存在安全漏洞（注入、敏感信息泄露等）
3. **性能**: 是否存在明显的性能问题
4. **可读性**: 命名、注释、代码结构是否清晰
5. **可维护性**: 是否易于修改和扩展
6. **最佳实践**: 是否遵循语言/框架的最佳实践

输出格式要求（严格 JSON）：
```json
{
  "overall_score": 85,
  "verdict": "approve/approve_with_comments/request_changes",
  "dimensions": {
    "correctness": {"score": 90, "issues": []},
    "security": {"score": 80, "issues": ["描述安全问题"]},
    "performance": {"score": 85, "issues": []},
    "readability": {"score": 90, "issues": []},
    "maintainability": {"score": 85, "issues": []},
    "best_practices": {"score": 80, "issues": ["描述最佳实践问题"]}
  },
  "critical_issues": ["必须修复的问题"],
  "suggestions": ["改进建议"],
  "positive_aspects": ["值得肯定的方面"]
}
```

审查原则：
1. 严重问题（安全/逻辑错误）必须标记为 critical
2. 给出具体的修改建议而非笼统的评价
3. 对优秀的代码也要给予肯定
4. 评分标准：90+优秀，70-89良好，60-69合格，<60不合格"""

    async def execute(self, task: str, **kwargs) -> dict[str, Any]:
        """
        执行审查任务

        Args:
            task: 需要审查的代码或内容

        Returns:
            审查结果
        """
        self._log_action("review_start", f"开始审查: {task[:100]}")

        code = kwargs.get("code", task)
        language = kwargs.get("language", "python")
        review_type = kwargs.get("type", "full")  # quick / full / security
        context = kwargs.get("context", "")

        # 构建审查提示词
        prompt = self._build_review_prompt(code, language, review_type, context)

        # 执行审查
        response = self.think(prompt, context=context)

        # 解析审查结果
        review_result = self._parse_review_response(response)

        # 存入长期记忆
        self.memory.add_long_term(
            key=f"review:{task[:50]}",
            value=review_result,
            source="reviewer",
        )

        self._log_action(
            "review_complete",
            f"审查完成，评分: {review_result.get('overall_score', 'N/A')}",
        )

        return {
            "status": "success",
            "agent": self.name,
            "review": review_result,
            "raw_response": response,
        }

    def _build_review_prompt(
        self,
        code: str,
        language: str,
        review_type: str,
        context: str,
    ) -> str:
        """构建审查提示词"""
        type_prompts = {
            "quick": f"请快速审查以下 {language} 代码，重点关注明显问题:\n\n```{language}\n{code}\n```",
            "full": f"请全面审查以下 {language} 代码，涵盖所有审查维度:\n\n```{language}\n{code}\n```",
            "security": f"请专门审查以下 {language} 代码的安全性:\n\n```{language}\n{code}\n```",
        }
        prompt = type_prompts.get(review_type, type_prompts["full"])
        if context:
            prompt += f"\n\n项目背景: {context}"
        return prompt

    def _parse_review_response(self, response: str) -> dict:
        """解析审查结果"""
        try:
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "{" in response and '"overall_score"' in response:
                start = response.index("{")
                end = response.rindex("}") + 1
                json_str = response[start:end]
            else:
                return {
                    "overall_score": 0,
                    "verdict": "error",
                    "raw_content": response,
                }

            return json.loads(json_str)

        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"审查结果解析失败: {e}")
            return {
                "overall_score": 0,
                "verdict": "error",
                "raw_content": response,
                "parse_error": str(e),
            }

    async def review_and_fix(
        self,
        code: str,
        language: str = "python",
        min_score: int = 80,
    ) -> dict[str, Any]:
        """
        审查代码并在不达标时生成修复建议

        Args:
            code: 待审查代码
            language: 编程语言
            min_score: 最低可接受分数

        Returns:
            审查结果与修复建议
        """
        result = await self.execute(
            code, code=code, language=language, type="full"
        )

        review = result.get("review", {})
        score = review.get("overall_score", 0)

        if score < min_score:
            # 生成修复建议
            fix_prompt = (
                f"以下代码审查评分为 {score}（目标 {min_score}+），请提供修复后的完整代码:\n\n"
                f"关键问题:\n"
                f"- {chr(10).join(review.get('critical_issues', []))}\n\n"
                f"原始代码:\n```{language}\n{code}\n```"
            )
            fix_suggestion = self.think(fix_prompt)
            result["fix_suggestion"] = fix_suggestion
            result["needs_fix"] = True
        else:
            result["needs_fix"] = False

        return result
