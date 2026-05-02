"""
Tico Agent System - 全局配置模块
支持环境变量与 .env 文件加载
"""

import os
from dataclasses import dataclass, field
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass
class LLMConfig:
    """大语言模型配置"""
    api_key: str = os.getenv("OPENAI_API_KEY", "")
    base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "4096"))
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))


@dataclass
class AgentConfig:
    """Agent 运行配置"""
    max_retries: int = 3
    retry_delay: float = 1.0
    max_iterations: int = 10
    verbose: bool = True


@dataclass
class MemoryConfig:
    """记忆模块配置"""
    backend: str = os.getenv("MEMORY_BACKEND", "file")  # file / redis
    file_path: str = os.getenv("MEMORY_FILE_PATH", "./data/memory.json")
    max_entries: int = 1000


@dataclass
class SystemConfig:
    """系统总配置"""
    llm: LLMConfig = field(default_factory=LLMConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)

    @classmethod
    def from_env(cls) -> "SystemConfig":
        """从环境变量构建配置"""
        return cls()


# 全局配置单例
config = SystemConfig.from_env()
