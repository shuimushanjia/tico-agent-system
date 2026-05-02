"""
Tico Agent System - 示例演示
展示多 Agent 协作的核心用法
"""

import asyncio
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

from core.orchestrator import Orchestrator
from core.llm_client import LLMClient
from core.memory import Memory
from agents import PlannerAgent, ResearcherAgent, CoderAgent, ReviewerAgent
from tools import ToolRegistry, WebSearchTool, CodeExecutionTool
from workflows import ResearchAndCodeWorkflow


async def demo_single_agent():
    """示例1: 单个 Agent 使用"""
    print("\n" + "=" * 60)
    print("示例1: 单个 Agent 使用")
    print("=" * 60)

    # 创建 LLM 客户端
    llm = LLMClient()

    # 使用快速对话
    response = llm.simple_chat("请用一句话介绍什么是 Agent 系统")
    print(f"回复: {response}")

    # 使用研究 Agent
    researcher = ResearcherAgent(llm=llm)
    result = await researcher.run("什么是多模态大模型？")
    print(f"\n研究结果: {result.get('status')}")
    if result.get("findings"):
        for f in result["findings"][:2]:
            print(f"  - {f['question']}: {f['answer'][:100]}...")


async def demo_tool_usage():
    """示例2: 工具调用"""
    print("\n" + "=" * 60)
    print("示例2: 工具调用")
    print("=" * 60)

    # 注册工具
    registry = ToolRegistry()
    registry.register(WebSearchTool())
    registry.register(CodeExecutionTool())

    print(f"已注册工具: {registry.list_tools()}")

    # 执行代码
    code_tool = registry.get("code_execute")
    result = code_tool.safe_execute(
        code="result = sum(range(1, 101))\nprint(f'1到100的和: {result}')"
    )
    print(f"代码执行结果: {result}")

    # 获取 OpenAI Schema
    schemas = registry.get_openai_schemas()
    print(f"工具 Schema 数量: {len(schemas)}")


async def demo_orchestrator():
    """示例3: 编排器使用"""
    print("\n" + "=" * 60)
    print("示例3: 多 Agent 编排")
    print("=" * 60)

    orchestrator = Orchestrator()

    # 快速对话
    response = await orchestrator.quick_chat("什么是 MCP 协议？")
    print(f"快速回复: {response[:200]}")

    # 查看状态
    status = orchestrator.get_status()
    print(f"\n编排器状态:")
    print(f"  - Agent 数量: {len(status['agents'])}")
    print(f"  - 工具数量: {len(status['tools'])}")
    for name, info in status["agents"].items():
        print(f"  - {name}: {info['role']}")


async def demo_workflow():
    """示例4: 完整工作流"""
    print("\n" + "=" * 60)
    print("示例4: 研究与编码工作流")
    print("=" * 60)

    workflow = ResearchAndCodeWorkflow()
    result = await workflow.execute(
        task="编写一个 Python 函数，实现快速排序算法",
        language="python",
        auto_fix=True,
    )

    print(f"\n工作流结果:")
    print(f"  - 状态: {result.get('status')}")
    print(f"  - 总耗时: {result.get('total_time', 0):.2f}s")
    for step_name, step_result in result.get("steps", {}).items():
        if step_result:
            print(f"  - {step_name}: {step_result.get('status', 'N/A')}")


async def demo_memory():
    """示例5: 记忆系统"""
    print("\n" + "=" * 60)
    print("示例5: 记忆系统")
    print("=" * 60)

    memory = Memory()

    # 添加短期记忆
    memory.add_short_term("user", "帮我写一个排序算法")
    memory.add_short_term("assistant", "好的，你需要哪种排序算法？")

    # 添加长期记忆
    memory.add_long_term("preference:language", "python", source="user")
    memory.add_long_term("preference:style", "简洁高效", source="user")

    # 检索
    results = memory.search_long_term("language")
    print(f"搜索 'language': {results}")

    # 摘要
    print(f"记忆摘要: {memory.summary()}")


async def main():
    """运行所有示例"""
    print("🤖 Tico Agent System - 功能演示")
    print("=" * 60)

    try:
        await demo_tool_usage()
        await demo_memory()
        # 以下示例需要配置 API Key
        # await demo_single_agent()
        # await demo_orchestrator()
        # await demo_workflow()
    except Exception as e:
        print(f"演示出错: {e}")
        print("提示: 部分示例需要配置 OPENAI_API_KEY 环境变量")

    print("\n✅ 演示完成!")


if __name__ == "__main__":
    asyncio.run(main())
