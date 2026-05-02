"""
ResearcherAgent - 研究 Agent
负责信息检索、资料搜集与知识整理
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


class ResearcherAgent(BaseAgent):
    """
    研究 Agent

    能力：
    - 多源信息检索（搜索引擎、文档库、API）
    - 信息去重与整合
    - 关键信息提取与摘要
    - 事实核查与交叉验证
    """

    def __init__(
        self,
        llm: Optional[LLMClient] = None,
        memory: Optional[Memory] = None,
        tools: Optional[ToolRegistry] = None,
        config: Optional[SystemConfig] = None,
    ):
        super().__init__(
            name="ResearcherAgent",
            role="信息研究员 - 检索、整理和分析信息",
            llm=llm,
            memory=memory,
            tools=tools,
            config=config,
        )

    def get_system_prompt(self) -> str:
        return """你是一个信息研究专家。你的职责是根据给定的研究主题，系统地检索和整理相关信息。

研究流程：
1. 分析研究目标，拆解关键问题
2. 针对每个关键问题进行信息检索
3. 对检索结果进行去重、筛选和验证
4. 整合信息，形成结构化的研究报告

输出格式要求（严格 JSON）：
```json
{
  "research_topic": "研究主题",
  "key_questions": ["问题1", "问题2"],
  "findings": [
    {
      "question": "对应的关键问题",
      "answer": "研究发现",
      "sources": ["来源1", "来源2"],
      "confidence": "high/medium/low"
    }
  ],
  "summary": "研究摘要",
  "recommendations": ["建议1", "建议2"]
}
```

研究原则：
1. 区分事实与观点
2. 标注信息来源
3. 评估信息可信度
4. 发现矛盾信息时进行交叉验证"""

    async def execute(self, task: str, **kwargs) -> dict[str, Any]:
        """
        执行研究任务

        Args:
            task: 研究主题或问题

        Returns:
            研究结果
        """
        self._log_action("research_start", f"开始研究: {task}")

        research_depth = kwargs.get("depth", "standard")  # quick / standard / deep
        context = kwargs.get("context", "")

        # 阶段1: 拆解研究问题
        questions = self._decompose_questions(task, context)
        self._log_action("decompose", f"拆解出 {len(questions)} 个关键问题")

        # 阶段2: 逐个问题检索
        findings = []
        for i, question in enumerate(questions):
            self._log_action("researching", f"[{i+1}/{len(questions)}] {question}")

            # 尝试使用搜索工具
            search_result = None
            if self.tools.has("web_search"):
                try:
                    search_result = self.use_tool("web_search", query=question)
                except Exception as e:
                    logger.warning(f"搜索工具调用失败: {e}")

            # 使用 LLM 综合分析
            research_prompt = self._build_research_prompt(
                question, search_result, research_depth
            )
            answer = self.think(research_prompt, context=context)

            findings.append({
                "question": question,
                "answer": answer,
                "has_search_result": search_result is not None,
                "confidence": "medium",
            })

        # 阶段3: 整合研究结论
        synthesis = self._synthesize(task, findings)

        # 存入长期记忆
        self.memory.add_long_term(
            key=f"research:{task[:50]}",
            value={"findings": findings, "synthesis": synthesis},
            source="researcher",
        )

        self._log_action("research_complete", "研究完成")

        return {
            "status": "success",
            "agent": self.name,
            "findings": findings,
            "synthesis": synthesis,
            "questions_count": len(questions),
            "depth": research_depth,
        }

    def _decompose_questions(self, task: str, context: str = "") -> list[str]:
        """拆解研究问题"""
        prompt = f"请将以下研究主题拆解为3-5个具体的关键研究问题，每行一个，只输出问题：\n\n主题: {task}"
        if context:
            prompt += f"\n\n背景: {context}"

        result = self.think(prompt)
        questions = [q.strip().lstrip("0123456789.-) ") for q in result.strip().split("\n") if q.strip()]
        return questions[:5]  # 最多5个

    def _build_research_prompt(
        self, question: str, search_result: Any, depth: str
    ) -> str:
        """构建研究提示词"""
        prompt = f"请研究以下问题并提供详细分析:\n\n问题: {question}\n\n"
        if search_result:
            prompt += f"搜索结果参考:\n{json.dumps(search_result, ensure_ascii=False)[:2000]}\n\n"

        depth_guide = {
            "quick": "请简洁回答（100字以内）。",
            "standard": "请提供中等详细程度的分析（300字左右）。",
            "deep": "请提供深入详细的分析，包含多角度论证（500字以上）。",
        }
        prompt += depth_guide.get(depth, depth_guide["standard"])
        return prompt

    def _synthesize(self, topic: str, findings: list[dict]) -> dict:
        """整合研究结论"""
        findings_text = json.dumps(findings, ensure_ascii=False, indent=2)
        prompt = (
            f"基于以下研究发现，请整合一份关于'{topic}'的研究摘要与建议：\n\n"
            f"{findings_text}\n\n"
            "请输出 JSON 格式: {\"summary\": \"...\", \"recommendations\": [...]}"
        )
        result = self.think(prompt)

        try:
            if "```json" in result:
                json_str = result.split("```json")[1].split("```")[0].strip()
            elif "{" in result:
                start = result.index("{")
                end = result.rindex("}") + 1
                json_str = result[start:end]
            else:
                json_str = result
            return json.loads(json_str)
        except (json.JSONDecodeError, ValueError):
            return {"summary": result, "recommendations": []}
