# 🤖 Tico Agent System

> 多智能体协作系统 — 基于 LLM 的 Agent 编排框架

## 项目简介

Tico Agent System 是一个多智能体协作框架，通过 **规划 → 研究 → 编码 → 审查** 的完整链路，实现复杂任务的自动化处理。系统采用分层 Agent 架构，各 Agent 各司其职、协同工作，由编排器统一调度。

### 核心特性

- 🧠 **多 Agent 协作** — 规划/研究/编码/审查四大 Agent 分工协作
- 🔧 **工具系统** — 可扩展的工具注册中心，支持网页搜索、代码执行、文件读写
- 💾 **记忆系统** — 短期对话记忆 + 长期知识积累，支持持久化存储
- 🔄 **智能编排** — 自动任务分解、依赖管理、结果聚合
- 🛡️ **安全执行** — 代码沙箱执行，模块黑白名单控制
- 📊 **执行追踪** — 完整的执行日志与 LLM 调用统计

## 系统架构

```
┌─────────────────────────────────────────────┐
│              Orchestrator (编排器)             │
│         任务调度 / Agent 管理 / 结果聚合        │
├──────┬──────┬──────────┬──────────┬─────────┤
│      │      │          │          │         │
│ ▼    │ ▼    │ ▼        │ ▼        │ ▼       │
│ Planner │ Researcher │ Coder │ Reviewer │  ...  │
│ 规划Agent│ 研究Agent  │编码Agent│ 审查Agent │       │
│         │           │       │         │       │
├─────────┴───────────┴───────┴─────────┴───────┤
│                 Tool Registry (工具注册中心)      │
│  WebSearch │ CodeExecute │ FileRead │ FileWrite  │
├───────────────────────────────────────────────┤
│                 Memory System (记忆系统)          │
│        短期记忆 (对话上下文) │ 长期记忆 (知识库)     │
├───────────────────────────────────────────────┤
│                 LLM Client (大模型客户端)          │
│        OpenAI Compatible API / 国产大模型适配      │
└───────────────────────────────────────────────┘
```

## 项目结构

```
tico-agent-system/
├── main.py                 # 主入口，支持 CLI 交互
├── config.py               # 全局配置
├── requirements.txt        # 依赖
├── .env.example            # 环境变量模板
├── .gitignore
├── LICENSE
│
├── core/                   # 核心模块
│   ├── orchestrator.py     # 多 Agent 编排器
│   ├── llm_client.py       # LLM 统一调用客户端
│   └── memory.py           # 记忆系统（短期+长期）
│
├── agents/                 # Agent 层
│   ├── base_agent.py       # Agent 基类
│   ├── planner_agent.py    # 规划 Agent — 任务分解
│   ├── researcher_agent.py # 研究 Agent — 信息检索
│   ├── coder_agent.py      # 编码 Agent — 代码生成
│   └── reviewer_agent.py   # 审查 Agent — 代码审查
│
├── tools/                  # 工具层
│   ├── base_tool.py        # 工具基类 + 注册中心
│   ├── search_tool.py      # 网页搜索工具
│   ├── code_tool.py        # 代码执行工具（沙箱）
│   └── file_tool.py        # 文件读写工具
│
├── workflows/              # 工作流
│   └── research_and_code.py # 研究→编码→审查 工作流
│
└── examples/               # 示例
    └── demo.py             # 功能演示
```

## 快速开始

### 安装

```bash
git clone https://github.com/your-username/tico-agent-system.git
cd tico-agent-system
pip install -r requirements.txt
```

### 配置

```bash
cp .env.example .env
# 编辑 .env 填入你的 API Key
```

### 运行

**交互模式：**
```bash
python main.py
```

**单任务模式：**
```bash
python main.py --mode task --task "分析 Python 和 Go 的并发模型差异"
```

**完整工作流：**
```bash
python main.py --mode workflow --task "实现一个二叉搜索树" --language python
```

**运行示例：**
```bash
python examples/demo.py
```

## 使用示例

### 1. 单个 Agent 使用

```python
import asyncio
from agents import ResearcherAgent

async def main():
    researcher = ResearcherAgent()
    result = await researcher.run("什么是 RAG 技术？")
    print(result)

asyncio.run(main())
```

### 2. 工具调用

```python
from tools import ToolRegistry, CodeExecutionTool

registry = ToolRegistry()
registry.register(CodeExecutionTool())

result = registry.get("code_execute").safe_execute(
    code="print('Hello, Tico!')"
)
print(result)
```

### 3. 完整工作流

```python
import asyncio
from workflows import ResearchAndCodeWorkflow

async def main():
    workflow = ResearchAndCodeWorkflow()
    result = await workflow.execute(
        task="编写一个 Python 快速排序算法",
        language="python",
        auto_fix=True,
    )
    print(f"完成! 耗时: {result['total_time']:.2f}s")

asyncio.run(main())
```

## Agent 详解

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| PlannerAgent | 任务分解与规划 | 复杂任务描述 | 子任务列表 + 执行顺序 |
| ResearcherAgent | 信息检索与整理 | 研究主题 | 研究发现 + 摘要 |
| CoderAgent | 代码生成与修改 | 编码需求 | 代码文件 + 依赖 |
| ReviewerAgent | 代码质量审查 | 代码内容 | 评分 + 问题列表 + 建议 |

## 扩展指南

### 添加新 Agent

```python
from agents.base_agent import BaseAgent

class MyCustomAgent(BaseAgent):
    def __init__(self, **kwargs):
        super().__init__(
            name="MyAgent",
            role="自定义角色描述",
            **kwargs,
        )

    def get_system_prompt(self) -> str:
        return "你的系统提示词..."

    async def execute(self, task: str, **kwargs):
        # 实现你的逻辑
        result = self.think(task)
        return {"status": "success", "result": result}
```

### 添加新工具

```python
from tools.base_tool import BaseTool

class MyCustomTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="my_tool",
            description="工具描述",
            parameters={
                "type": "object",
                "properties": {
                    "input": {"type": "string", "description": "输入"}
                },
                "required": ["input"],
            },
        )

    def execute(self, **kwargs):
        # 实现工具逻辑
        return {"result": "done"}
```

## 技术栈

- **语言**: Python 3.10+
- **LLM 接口**: OpenAI Compatible API
- **HTTP 客户端**: httpx
- **配置管理**: python-dotenv

## License

[MIT License](LICENSE)
