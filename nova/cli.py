from __future__ import annotations
import argparse
import asyncio
import logging
import signal
from pathlib import Path
from typing import Any, Dict, List, Optional

from nova.agent import NovaDeepAgent
from nova.common.helper import load_env_file
from nova.common.logger import set_log_level
from nova.common.models import Thread
from nova.agent.memory import MemoryManager
from nova.agent.token import TokenManager
from nova.config import NovaConfig
from nova.store import MarkdownMemoryStore, SqliteStateStore
from langchain_core.tools import StructuredTool


class NovaCLI:
    """CLI orchestrator for tool init, skill loading, and agent execution."""

    def __init__(
        self, 
        cfg: NovaConfig, 
        args: argparse.Namespace
    ) -> None:
        
        self.cfg = cfg
        self.args = args
        self.mcp_loader = None

    @staticmethod
    def _dedupe_tools(tools: List[StructuredTool]) -> List[StructuredTool]:
        deduped: List[StructuredTool] = []
        seen_names = set()
        for tool in tools:
            name = getattr(tool, "name", None)
            if name and name in seen_names:
                continue
            if name:
                seen_names.add(name)
            deduped.append(tool)
        return deduped

    def configure_logging(self) -> None:
        level_name = self.args.log_level or self.cfg.get("logging.level", "INFO")
        level = getattr(logging, str(level_name).upper(), logging.INFO)
        set_log_level(level)

    async def initialize_tools(self) -> List[StructuredTool]:

        tools: List[StructuredTool] = []

        if self.cfg.is_mcp_enabled():
            from nova.tools.mcp.loader import MCPToolLoader

            mcp_cfgs = self.cfg.get_mcp_configs()
            if mcp_cfgs:
                self.mcp_loader = MCPToolLoader(mcp_cfgs)
                await self.mcp_loader.load_and_register()
                tools.extend(self.mcp_loader.get_loaded_tools())

        return self._dedupe_tools(tools)

    def build_agent(self, tools: List[StructuredTool]) -> NovaDeepAgent:
        short_memory = None
        token_manager = None
        if self.cfg.is_memory_enabled():
            short_memory = SqliteStateStore(
                db_path=self.cfg.get_resolved_memory_db_path()
            )
            token_manager = TokenManager(short_memory)

        long_memory = MarkdownMemoryStore(
            base_dir=self.cfg.get_resolved_knowledge_dir()
        )

        memory_manager = None
        if short_memory and long_memory:
            memory_manager = MemoryManager(
                conversation_store=short_memory,
                knowledge_store=long_memory,
                model=self.cfg.get_agent_model(),
            )

        skills = self.cfg.get_virtual_skills()
        memory_files = self.cfg.get_virtual_long_term_files()

        kwargs: Dict[str, Any] = {}
        model = self.cfg.get_agent_model()
        if model:
            kwargs["model"] = model
        if self.cfg.is_debug():
            kwargs["debug"] = True

        interrupt_cfg = self.cfg.get_interrupt_config()
        if interrupt_cfg:
            kwargs["interrupt_on"] = interrupt_cfg

        if self.cfg.are_subagents_enabled():
            subs = self.cfg.get_subagent_configs()
            if subs:
                kwargs["subagents"] = subs

        if memory_files:
            kwargs["memory"] = memory_files

        return NovaDeepAgent(
            tools=tools,
            skills=skills,
            token_manager=token_manager,
            memory_manager=memory_manager,
            system_prompt=self.cfg.get_system_prompt(),
            **kwargs,
        )

    async def run(self) -> int:
        self.configure_logging()
        tools = await self.initialize_tools()

        print("======Current Tools:======")
        for tool in tools:
            print(f"- {tool.name}")

        agent = self.build_agent(tools)
        thread = None if self.args.no_thread else Thread(thread_id=self.args.thread_id)

        try:
            return await _run_repl(
                agent, 
                thread,
                show_banner=not self.args.no_banner,
                display_process=self.args.display_process,
                max_iterations=self.cfg.get_max_iterations(),
                auto_save_memory=self.cfg.is_long_term_auto_save_enabled(),
            )
        finally:
            if self.mcp_loader:
                await self.mcp_loader.disconnect()
            if agent.conversation_store and hasattr(agent.conversation_store, "aclose"):
                await agent.conversation_store.aclose()


async def _save_long_term_memory(agent: NovaDeepAgent, thread: Thread) -> None:
    """Summarize a thread's conversation and persist to long-term memory.

    Handles the double-Ctrl+C scenario:
    1. Block new SIGINT at OS level.
    2. Drain the pending cancellation that asyncio already queued.
    3. Perform the (potentially slow) LLM save uninterrupted.
    4. Restore SIGINT handling.
    """
    if not agent.memory_manager:
        return

    # 1. Block new SIGINT from the OS
    original_handler = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    # 2. Flush any cancellation the event loop already queued
    try:
        await asyncio.sleep(0)
    except asyncio.CancelledError:
        task = asyncio.current_task()
        if task is not None:
            task.uncancel()

    print("📝 Saving long-term memory…")
    try:
        saved = await agent.memory_manager.summarize_and_save(thread)
        print("✅ Long-term memory updated")
    except Exception as exc:
        print(f"⚠️  Memory save failed: {exc}")
    finally:
        signal.signal(signal.SIGINT, original_handler)


async def _run_repl(
    agent: NovaDeepAgent, 
    thread: Optional[Thread], 
    show_banner: bool = True,
    display_process: bool = False,
    max_iterations: int = 50,
    auto_save_memory: bool = True,
) -> int:
    
    current_thread = thread
    dirty_threads: set[str] = set()

    if show_banner:
        print(r"""
            ███╗   ██╗ ██████╗ ██╗   ██╗ █████╗
            ████╗  ██║██╔═══██╗██║   ██║██╔══██╗
            ██╔██╗ ██║██║   ██║██║   ██║███████║
            ██║╚██╗██║██║   ██║╚██╗ ██╔╝██╔══██║
            ██║ ╚████║╚██████╔╝ ╚████╔╝ ██║  ██║
            ╚═╝  ╚═══╝ ╚═════╝   ╚═══╝  ╚═╝  ╚═╝
        """)
        print("Commands: /exit, /thread <id>, /clear, /usage, /save")

    try:
        while True:
            try:
                text = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not text:
                continue

            if text in {"/exit", "/quit"}:
                break

            if text.startswith("/thread "):
                old_thread = current_thread
                new_id = text.split(" ", 1)[1].strip()
                current_thread = Thread(thread_id=new_id) if new_id else None
                print(f"thread_id={current_thread.thread_id if current_thread else None}")
                if old_thread and old_thread.thread_id in dirty_threads:
                    if auto_save_memory:
                        await _save_long_term_memory(agent, old_thread)
                    dirty_threads.discard(old_thread.thread_id)
                continue

            if text == "/clear":
                if current_thread:
                    cleared = await agent.clear_conversation(current_thread)
                    print("cleared" if cleared else "failed")
                else:
                    print("No thread set")
                continue

            if text == "/usage":
                tid = current_thread.thread_id if current_thread else None
                summary = await agent.token_manager.get_usage_summary(tid)
                print(summary)
                continue

            if text == "/save":
                if not auto_save_memory:
                    continue
                if current_thread:
                    await _save_long_term_memory(agent, current_thread)
                    dirty_threads.discard(current_thread.thread_id)
                else:
                    print("No thread set")
                continue

            try:
                result = await agent.arun(
                    query=text,
                    thread=current_thread,
                    display_process=display_process,
                    max_iterations=max_iterations,
                    stream=False,
                )
                if current_thread:
                    dirty_threads.add(current_thread.thread_id)
                print(f"nova> {result.get('response', '')}")
            except KeyboardInterrupt:
                print("\n⏹️  Generation interrupted")
                if current_thread:
                    dirty_threads.add(current_thread.thread_id)

    except KeyboardInterrupt:
        print("\n⏹️  Interrupted")
    finally:
        # Graceful shutdown: save long-term memory before caller closes SQLite
        if auto_save_memory and current_thread and current_thread.thread_id in dirty_threads:
            await _save_long_term_memory(agent, current_thread)

    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Nova Agent CLI")
    parser.add_argument(
        "-c",
        "--config",
        default=str(Path(__file__).parent / "config" / "nova_config.yaml"),
        help="Path to config YAML",
    )
    parser.add_argument("-t", "--thread-id", default="default", help="Conversation thread id")
    parser.add_argument("--no-thread", action="store_true", help="Disable thread_id")
    parser.add_argument("--no-banner", action="store_true", help="Hide REPL welcome banner")
    parser.add_argument("--display-process", action="store_true", help="Display intermediate steps (tool calls, results, middleware) in console")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])

    return parser


async def _async_main(args: argparse.Namespace) -> int:
    cfg = NovaConfig(args.config)
    cli = NovaCLI(cfg, args)
    return await cli.run()


def cli_entry() -> None:
    load_env_file()
    parser = _build_parser()
    args = parser.parse_args()
    try:
        raise SystemExit(asyncio.run(_async_main(args)))
    except KeyboardInterrupt:
        raise SystemExit(130)