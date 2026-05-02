"""
FileTool - 文件读写工具
支持代码文件的读取与写入
"""

import logging
from pathlib import Path
from typing import Any, Optional

from .base_tool import BaseTool

logger = logging.getLogger(__name__)


class FileReadTool(BaseTool):
    """文件读取工具"""

    def __init__(self, allowed_dirs: Optional[list[str]] = None):
        super().__init__(
            name="file_read",
            description="读取指定路径的文件内容",
            parameters={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件路径",
                    },
                    "encoding": {
                        "type": "string",
                        "description": "文件编码，默认utf-8",
                        "default": "utf-8",
                    },
                    "max_lines": {
                        "type": "integer",
                        "description": "最大读取行数，0表示全部",
                        "default": 0,
                    },
                },
                "required": ["path"],
            },
        )
        self.allowed_dirs = [Path(d).resolve() for d in (allowed_dirs or [])]

    def execute(self, **kwargs) -> dict[str, Any]:
        """执行文件读取"""
        path = kwargs.get("path", "")
        encoding = kwargs.get("encoding", "utf-8")
        max_lines = kwargs.get("max_lines", 0)

        file_path = Path(path).resolve()

        # 安全检查
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")
        if self.allowed_dirs and not any(
            str(file_path).startswith(str(d)) for d in self.allowed_dirs
        ):
            raise PermissionError(f"无权访问该路径: {path}")

        content = file_path.read_text(encoding=encoding)

        if max_lines > 0:
            lines = content.split("\n")[:max_lines]
            content = "\n".join(lines)
            truncated = True
        else:
            truncated = False

        return {
            "path": str(file_path),
            "content": content,
            "size": file_path.stat().st_size,
            "truncated": truncated,
        }


class FileWriteTool(BaseTool):
    """文件写入工具"""

    def __init__(self, allowed_dirs: Optional[list[str]] = None):
        super().__init__(
            name="file_write",
            description="将内容写入指定路径的文件",
            parameters={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "文件路径",
                    },
                    "content": {
                        "type": "string",
                        "description": "文件内容",
                    },
                    "encoding": {
                        "type": "string",
                        "description": "文件编码，默认utf-8",
                        "default": "utf-8",
                    },
                    "create_dirs": {
                        "type": "boolean",
                        "description": "是否自动创建父目录",
                        "default": True,
                    },
                },
                "required": ["path", "content"],
            },
        )
        self.allowed_dirs = [Path(d).resolve() for d in (allowed_dirs or [])]

    def execute(self, **kwargs) -> dict[str, Any]:
        """执行文件写入"""
        path = kwargs.get("path", "")
        content = kwargs.get("content", "")
        encoding = kwargs.get("encoding", "utf-8")
        create_dirs = kwargs.get("create_dirs", True)

        file_path = Path(path).resolve()

        # 安全检查
        if self.allowed_dirs and not any(
            str(file_path).startswith(str(d)) for d in self.allowed_dirs
        ):
            raise PermissionError(f"无权写入该路径: {path}")

        if create_dirs:
            file_path.parent.mkdir(parents=True, exist_ok=True)

        file_path.write_text(content, encoding=encoding)

        return {
            "path": str(file_path),
            "size": len(content.encode(encoding)),
            "created": not file_path.exists(),
        }
