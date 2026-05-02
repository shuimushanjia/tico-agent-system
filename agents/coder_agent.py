"""
CoderAgent - 编码 Agent
负责代码生成、修改与调试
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


class CoderAgent(BaseAgent):
    """
    编码 Agent

    能力：
    - 根据需求生成代码
    - 代码审查与优化
    - Bug 修复与调试
    - 代码重构
    - 单元测试生成
    """

    def __init__(
        self,
        llm: Optional[LLMClient] = None,
        memory: Optional[Memory] = None,
        tools: Optional[ToolRegistry] = None,
        config: Optional[SystemConfig] = None,
    ):
        super().__init__(
            name="CoderAgent",
            role="高级工程师 - 编写、修改和优化代码",
            llm=llm,
            memory=memory,
            tools=tools,
            config=config,
        )

    def get_system_prompt(self) -> str:
        return """你是一个高级软件工程师。你的职责是根据需求编写高质量的代码。

编码原则：
1. 代码风格遵循 PEP 8 / 社区规范
2. 函数单一职责，模块化设计
3. 必要的注释与文档字符串
4. 错误处理完善，不吞异常
5. 考虑边界条件与安全性
6. 优先可读性，其次优化性能

输出格式要求（严格 JSON）：
```json
{
  "task_type": "create/modify/debug/refactor/test",
  "language": "python",
  "files": [
    {
      "path": "文件路径",
      "action": "create/modify",
      "content": "文件内容",
      "description": "说明"
    }
  ],
  "dependencies": ["依赖包列表"],
  "test_suggestion": "测试建议"
}
```

如果只需要输出单个代码片段，可以直接输出代码块，无需 JSON 包装。"""

    async def execute(self, task: str, **kwargs) -> dict[str, Any]:
        """
        执行编码任务

        Args:
            task: 编码需求描述

        Returns:
            编码结果
        """
        self._log_action("code_start", f"开始编码: {task}")

        code_type = kwargs.get("type", "create")  # create/modify/debug/refactor/test
        language = kwargs.get("language", "python")
        existing_code = kwargs.get("existing_code", "")
        context = kwargs.get("context", "")

        # 阶段1: 理解需求
        prompt = self._build_code_prompt(task, code_type, language, existing_code, context)
        self._log_action("understanding", f"任务类型: {code_type}, 语言: {language}")

        # 阶段2: 生成代码
        response = self.think(prompt, context=context)

        # 阶段3: 解析输出
        code_result = self._parse_code_response(response)

        # 阶段4: 如果有文件写入工具，执行写入
        if code_result.get("files") and self.tools.has("file_write"):
            for file_info in code_result["files"]:
                try:
                    self.use_tool(
                        "file_write",
                        path=file_info["path"],
                        content=file_info["content"],
                    )
                    self._log_action("file_written", file_info["path"])
                except Exception as e:
                    self._log_action("file_write_error", f"写入 {file_info['path']} 失败: {e}")

        # 存入长期记忆
        self.memory.add_long_term(
            key=f"code:{task[:50]}",
            value=code_result,
            source="coder",
        )

        self._log_action("code_complete", "编码完成")

        return {
            "status": "success",
            "agent": self.name,
            "code_result": code_result,
            "raw_response": response,
        }

    def _build_code_prompt(
        self,
        task: str,
        code_type: str,
        language: str,
        existing_code: str,
        context: str,
    ) -> str:
        """构建编码提示词"""
        type_prompts = {
            "create": f"请用 {language} 编写以下功能的代码:\n{task}",
            "modify": f"请修改以下 {language} 代码以满足新需求:\n需求: {task}\n\n现有代码:\n```\n{existing_code}\n```",
            "debug": f"请调试以下 {language} 代码中的问题:\n问题描述: {task}\n\n代码:\n```\n{existing_code}\n```",
            "refactor": f"请重构以下 {language} 代码:\n重构目标: {task}\n\n原始代码:\n```\n{existing_code}\n```",
            "test": f"请为以下 {language} 代码编写单元测试:\n测试要求: {task}\n\n被测代码:\n```\n{existing_code}\n```",
        }
        prompt = type_prompts.get(code_type, type_prompts["create"])
        if context:
            prompt += f"\n\n项目上下文: {context}"
        return prompt

    def _parse_code_response(self, response: str) -> dict:
        """解析编码结果"""
        try:
            if "```json" in response:
                json_str = response.split("```json")[1].split("```")[0].strip()
            elif "{" in response and '"files"' in response:
                start = response.index("{")
                end = response.rindex("}") + 1
                json_str = response[start:end]
            else:
                # 非 JSON 格式，提取代码块
                files = []
                if "```" in response:
                    parts = response.split("```")
                    for i in range(1, len(parts), 2):
                        code_block = parts[i]
                        # 去掉语言标识
                        lines = code_block.split("\n")
                        lang = lines[0].strip() if lines else ""
                        content = "\n".join(lines[1:]) if len(lines) > 1 else code_block
                        files.append({
                            "path": f"generated_{len(files)+1}{'.' + lang if lang else '.py'}",
                            "action": "create",
                            "content": content.strip(),
                            "description": "自动提取的代码块",
                        })
                return {
                    "task_type": "create",
                    "files": files if files else [],
                    "raw_content": response,
                }

            return json.loads(json_str)

        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"代码结果解析失败: {e}")
            return {
                "task_type": "create",
                "files": [],
                "raw_content": response,
                "parse_error": str(e),
            }

    async def fix_code(
        self,
        code: str,
        error_message: str,
        language: str = "python",
    ) -> dict[str, Any]:
        """
        修复代码中的错误

        Args:
            code: 有问题的代码
            error_message: 错误信息
            language: 编程语言

        Returns:
            修复结果
        """
        return await self.execute(
            f"修复以下错误: {error_message}",
            type="debug",
            language=language,
            existing_code=code,
        )

    async def generate_tests(
        self,
        code: str,
        framework: str = "pytest",
        language: str = "python",
    ) -> dict[str, Any]:
        """
        为代码生成测试

        Args:
            code: 被测代码
            framework: 测试框架
            language: 编程语言

        Returns:
            测试代码
        """
        return await self.execute(
            f"使用 {framework} 框架编写完整的单元测试",
            type="test",
            language=language,
            existing_code=code,
        )
