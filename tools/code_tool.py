"""
CodeExecutionTool - 代码执行工具
支持安全执行 Python 代码片段
"""

import sys
import io
import logging
import traceback
from typing import Any

from .base_tool import BaseTool

logger = logging.getLogger(__name__)


class CodeExecutionTool(BaseTool):
    """
    代码执行工具

    在受限环境中执行 Python 代码片段，捕获输出与异常
    """

    # 安全限制：禁止导入的模块
    BLOCKED_MODULES = {
        "os", "subprocess", "shutil", "signal",
        "socket", "http", "urllib", "requests",
        "ctypes", "multiprocessing", "threading",
    }

    def __init__(self, timeout: int = 30):
        super().__init__(
            name="code_execute",
            description="执行 Python 代码片段并返回输出结果",
            parameters={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要执行的 Python 代码",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "执行超时时间（秒），默认30",
                        "default": 30,
                    },
                },
                "required": ["code"],
            },
        )
        self.timeout = timeout

    def execute(self, **kwargs) -> dict[str, Any]:
        """
        执行代码

        Args:
            code: Python 代码字符串
            timeout: 超时时间

        Returns:
            执行结果（stdout, stderr, return_value）
        """
        code = kwargs.get("code", "")
        if not code:
            raise ValueError("代码不能为空")

        # 安全校验
        security_check = self._security_check(code)
        if not security_check["safe"]:
            return {
                "success": False,
                "error": f"安全检查未通过: {security_check['reason']}",
                "stdout": "",
                "stderr": "",
            }

        # 执行代码
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()

        try:
            old_stdout = sys.stdout
            old_stderr = sys.stderr
            sys.stdout = stdout_capture
            sys.stderr = stderr_capture

            # 创建受限执行环境
            exec_globals = {
                "__builtins__": self._get_safe_builtins(),
                "print": print,
                "range": range,
                "len": len,
                "str": str,
                "int": int,
                "float": float,
                "list": list,
                "dict": dict,
                "set": set,
                "tuple": tuple,
                "bool": bool,
                "sorted": sorted,
                "enumerate": enumerate,
                "zip": zip,
                "map": map,
                "filter": filter,
                "sum": sum,
                "max": max,
                "min": min,
                "abs": abs,
                "round": round,
                "type": type,
                "isinstance": isinstance,
                "json": __import__("json"),
                "math": __import__("math"),
                "re": __import__("re"),
                "datetime": __import__("datetime"),
                "collections": __import__("collections"),
                "itertools": __import__("itertools"),
            }

            exec(code, exec_globals)

            stdout_val = stdout_capture.getvalue()
            stderr_val = stderr_capture.getvalue()

            return {
                "success": True,
                "stdout": stdout_val,
                "stderr": stderr_val,
            }

        except Exception as e:
            return {
                "success": False,
                "stdout": stdout_capture.getvalue(),
                "stderr": traceback.format_exc(),
                "error": str(e),
                "error_type": type(e).__name__,
            }

        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

    def _security_check(self, code: str) -> dict[str, Any]:
        """代码安全检查"""
        # 检查禁止的导入
        for module in self.BLOCKED_MODULES:
            if f"import {module}" in code or f"from {module}" in code:
                return {
                    "safe": False,
                    "reason": f"禁止导入模块: {module}",
                }

        # 检查危险操作
        dangerous_patterns = [
            "eval(", "exec(", "compile(",
            "__import__", "getattr(", "setattr(",
            "delattr(", "globals()", "locals()",
            "open(", "input(",
        ]
        for pattern in dangerous_patterns:
            if pattern in code:
                return {
                    "safe": False,
                    "reason": f"检测到潜在危险操作: {pattern}",
                }

        return {"safe": True, "reason": ""}

    def _get_safe_builtins(self) -> dict:
        """获取安全的内置函数集合"""
        safe_builtins = {
            "print": print, "range": range, "len": len,
            "str": str, "int": int, "float": float,
            "list": list, "dict": dict, "set": set,
            "tuple": tuple, "bool": bool, "bytes": bytes,
            "sorted": sorted, "enumerate": enumerate,
            "zip": zip, "map": map, "filter": filter,
            "sum": sum, "max": max, "min": min,
            "abs": abs, "round": round, "type": type,
            "isinstance": isinstance, "True": True, "False": False,
            "None": None,
        }
        return safe_builtins
