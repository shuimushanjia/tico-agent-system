"""
Tico Agent System - 主入口
支持 CLI 交互与一键运行
"""

import asyncio
import argparse
import logging
import sys

from core.orchestrator import Orchestrator
from workflows import ResearchAndCodeWorkflow

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("tico_agent.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


async def run_interactive():
    """交互模式"""
    orchestrator = Orchestrator()

    print("=" * 60)
    print("  🤖 Tico Agent System - 多智能体协作系统")
    print("  输入任务描述开始，输入 quit 退出")
    print("=" * 60)

    while True:
        try:
            user_input = input("\n👤 你: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                print("👋 再见！")
                break

            # 判断任务类型
            if any(kw in user_input for kw in ("写", "编", "实现", "开发", "生成代码")):
                # 编码工作流
                workflow = ResearchAndCodeWorkflow(orchestrator)
                result = await workflow.execute(user_input)
                print(f"\n🤖 工作流完成!")
                print(f"   - 研究阶段: {result['steps']['research'].get('status', 'N/A')}")
                print(f"   - 编码阶段: {result['steps']['code'].get('status', 'N/A')}")
                print(f"   - 审查阶段: {result['steps']['review'].get('status', 'N/A') if result['steps']['review'] else '跳过'}")
                if result['steps'].get('fix'):
                    print(f"   - 修复阶段: {result['steps']['fix'].get('status', 'N/A')}")
                print(f"   - 总耗时: {result.get('total_time', 0):.2f}s")

            elif any(kw in user_input for kw in ("研究", "调查", "了解", "查")):
                # 研究工作流
                result = await orchestrator.researcher.run(user_input)
                if result.get("status") == "success":
                    synthesis = result.get("synthesis", {})
                    print(f"\n🤖 研究完成!")
                    print(f"   摘要: {synthesis.get('summary', 'N/A')[:200]}")
                    if synthesis.get("recommendations"):
                        print("   建议:")
                        for rec in synthesis["recommendations"][:3]:
                            print(f"   - {rec}")
                else:
                    print(f"\n❌ 研究失败: {result.get('error', '未知错误')}")

            else:
                # 普通对话
                response = await orchestrator.quick_chat(user_input)
                print(f"\n🤖 {response}")

        except KeyboardInterrupt:
            print("\n👋 再见！")
            break
        except Exception as e:
            logger.error(f"处理失败: {e}")
            print(f"\n❌ 处理出错: {e}")


async def run_task(task: str, mode: str = "sequential"):
    """单次任务模式"""
    orchestrator = Orchestrator()
    result = await orchestrator.run(task, mode=mode)

    print(f"\n{'='*60}")
    print(f"任务: {task}")
    print(f"状态: {result.get('status')}")
    if result.get("data", {}).get("summary"):
        summary = result["data"]["summary"]
        print(f"完成步骤: {summary.get('success_steps', 0)}/{summary.get('total_steps', 0)}")
        print(f"成功率: {summary.get('success_rate', 'N/A')}")
    print(f"LLM 调用: {result.get('data', {}).get('llm_usage', {})}")
    print(f"{'='*60}")

    return result


async def run_workflow(task: str, language: str = "python"):
    """完整工作流模式"""
    workflow = ResearchAndCodeWorkflow()
    result = await workflow.execute(task, language=language)
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Tico Agent System - 多智能体协作系统"
    )
    parser.add_argument(
        "--mode",
        choices=["interactive", "task", "workflow"],
        default="interactive",
        help="运行模式: interactive(交互) / task(单任务) / workflow(完整工作流)",
    )
    parser.add_argument(
        "--task", "-t",
        type=str,
        default="",
        help="任务描述（task/workflow 模式必需）",
    )
    parser.add_argument(
        "--language", "-l",
        type=str,
        default="python",
        help="编程语言（workflow 模式，默认 python）",
    )

    args = parser.parse_args()

    if args.mode == "interactive":
        asyncio.run(run_interactive())
    elif args.mode == "task":
        if not args.task:
            print("❌ task 模式需要通过 --task 指定任务描述")
            sys.exit(1)
        asyncio.run(run_task(args.task))
    elif args.mode == "workflow":
        if not args.task:
            print("❌ workflow 模式需要通过 --task 指定任务描述")
            sys.exit(1)
        result = asyncio.run(run_workflow(args.task, args.language))
        print(f"\n✅ 工作流完成 | 耗时: {result.get('total_time', 0):.2f}s")


if __name__ == "__main__":
    main()
