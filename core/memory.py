"""
记忆模块 - Agent 的短期与长期记忆管理
支持对话上下文保持、知识积累与检索
"""

import json
import time
import logging
from pathlib import Path
from typing import Any, Optional

from config import MemoryConfig

logger = logging.getLogger(__name__)


class Memory:
    """Agent 记忆系统"""

    def __init__(self, config: Optional[MemoryConfig] = None):
        self.config = config or MemoryConfig()
        self._short_term: list[dict[str, Any]] = []
        self._long_term: list[dict[str, Any]] = []
        self._load_long_term()

    def _load_long_term(self):
        """从持久化存储加载长期记忆"""
        if self.config.backend == "file":
            path = Path(self.config.file_path)
            if path.exists():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    self._long_term = data.get("memories", [])
                    logger.info(f"已加载 {len(self._long_term)} 条长期记忆")
                except Exception as e:
                    logger.warning(f"加载长期记忆失败: {e}")
                    self._long_term = []

    def _save_long_term(self):
        """持久化长期记忆"""
        if self.config.backend == "file":
            path = Path(self.config.file_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {"memories": self._long_term[-self.config.max_entries:]}
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_short_term(self, role: str, content: str, metadata: Optional[dict] = None):
        """
        添加短期记忆（对话上下文）

        Args:
            role: 角色 (user/assistant/system/tool)
            content: 内容
            metadata: 附加元数据
        """
        entry = {
            "role": role,
            "content": content,
            "timestamp": time.time(),
            "metadata": metadata or {},
        }
        self._short_term.append(entry)
        logger.debug(f"短期记忆添加: [{role}] {content[:50]}...")

    def add_long_term(self, key: str, value: Any, source: str = "unknown"):
        """
        添加长期记忆（知识积累）

        Args:
            key: 知识键
            value: 知识值
            source: 来源标记
        """
        entry = {
            "key": key,
            "value": value,
            "source": source,
            "timestamp": time.time(),
        }
        # 检查是否已存在同 key 的记忆，若存在则更新
        for i, m in enumerate(self._long_term):
            if m["key"] == key:
                self._long_term[i] = entry
                self._save_long_term()
                logger.debug(f"长期记忆更新: {key}")
                return

        self._long_term.append(entry)
        self._save_long_term()
        logger.debug(f"长期记忆添加: {key}")

    def get_short_term_messages(self, limit: int = 20) -> list[dict[str, str]]:
        """
        获取短期记忆的 LLM 消息格式

        Args:
            limit: 最大返回条数

        Returns:
            适合直接传入 LLM 的消息列表
        """
        recent = self._short_term[-limit:]
        return [{"role": m["role"], "content": m["content"]} for m in recent]

    def search_long_term(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        简易关键词搜索长期记忆

        Args:
            query: 搜索关键词
            top_k: 返回前 K 条

        Returns:
            匹配的记忆条目列表
        """
        query_lower = query.lower()
        scored = []
        for entry in self._long_term:
            key_lower = entry["key"].lower()
            value_str = str(entry["value"]).lower()
            # 简易评分：key 完全匹配 +5，key 包含 +3，value 包含 +1
            score = 0
            if query_lower == key_lower:
                score += 5
            elif query_lower in key_lower:
                score += 3
            if query_lower in value_str:
                score += 1
            if score > 0:
                scored.append((score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [entry for _, entry in scored[:top_k]]

    def clear_short_term(self):
        """清空短期记忆"""
        self._short_term.clear()
        logger.info("短期记忆已清空")

    @property
    def short_term_count(self) -> int:
        return len(self._short_term)

    @property
    def long_term_count(self) -> int:
        return len(self._long_term)

    def summary(self) -> dict:
        """返回记忆系统摘要"""
        return {
            "short_term_entries": self.short_term_count,
            "long_term_entries": self.long_term_count,
            "backend": self.config.backend,
        }
