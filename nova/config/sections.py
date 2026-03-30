from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from nova.common.enums import MCPTransportMode
from nova.common.models import MCPClientConfig


@dataclass
class AgentConfig:
    """``agent:`` section."""

    name: str = "nova"
    model: Optional[str] = None
    system_prompt_file: Optional[str] = None
    debug: bool = False
    max_iterations: int = 50

    # Resolved at runtime (not from YAML directly)
    _system_prompt_content: Optional[str] = field(default=None, repr=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], config_dir: Path) -> AgentConfig:
        cfg = cls(
            name=data.get("name", "nova"),
            model=data.get("model"),
            system_prompt_file=data.get("system_prompt_file"),
            debug=data.get("debug", False),
            max_iterations=int(data.get("max_iterations", 50)),
        )
        # Resolve system prompt content eagerly
        if cfg.system_prompt_file:
            prompt_path = config_dir / cfg.system_prompt_file
            if prompt_path.exists():
                cfg._system_prompt_content = prompt_path.read_text(encoding="utf-8")
        return cfg

    def get_system_prompt(self) -> Optional[str]:
        return self._system_prompt_content


@dataclass
class MemoryConfig:
    """``memory:`` section (short_term + long_term)."""

    short_term_enabled: bool = True
    database_path: str = ".nova/memory.db"

    long_term_enabled: bool = True
    long_term_auto_save: bool = True
    knowledge_dir: str = ".nova/knowledge"
    long_term_files: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MemoryConfig:
        st = data.get("short_term", {})
        lt = data.get("long_term", {})
        return cls(
            short_term_enabled=st.get("enabled", True),
            database_path=st.get("database_path", ".nova/memory.db"),
            long_term_enabled=lt.get("enabled", True),
            long_term_auto_save=lt.get("auto_save", True),
            knowledge_dir=lt.get("knowledge_dir", ".nova/knowledge"),
            long_term_files=lt.get("files", []),
        )


@dataclass
class ToolsConfig:
    """``tools:`` section."""

    mcp_enabled: bool = False
    _servers_raw: List[Dict[str, Any]] = field(default_factory=list, repr=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ToolsConfig:
        mcp = data.get("mcp", {})
        return cls(
            mcp_enabled=mcp.get("enabled", False),
            _servers_raw=mcp.get("servers", []),
        )

    def get_mcp_configs(self) -> List[MCPClientConfig]:
        if not self.mcp_enabled:
            return []

        configs: List[MCPClientConfig] = []
        for server in self._servers_raw:
            if not server.get("enabled", True):
                continue

            transport = server.get("transport", "stdio")

            if transport == "stdio":
                configs.append(MCPClientConfig(
                    transport=MCPTransportMode.STDIO,
                    stdio_command=server.get("command", []) + server.get("args", []),
                    timeout=server.get("timeout", 30.0),
                    max_retries=server.get("max_retries", 3),
                ))
            elif transport == "sse":
                configs.append(MCPClientConfig(
                    transport=MCPTransportMode.SSE,
                    sse_url=server.get("url"),
                    sse_headers=server.get("headers"),
                    timeout=server.get("timeout", 30.0),
                    max_retries=server.get("max_retries", 3),
                ))
        return configs


@dataclass
class SkillsConfig:
    """``skills:`` section."""

    enabled: bool = True
    directory: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SkillsConfig:
        return cls(
            enabled=data.get("enabled", True),
            directory=data.get("directory"),
        )


@dataclass
class SubagentConfig:
    """``subagents:`` section."""

    enabled: bool = False
    agents: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> SubagentConfig:
        return cls(
            enabled=data.get("enabled", False),
            agents=data.get("agents", []),
        )

    def get_enabled_agents(self) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []
        return [a for a in self.agents if a.get("enabled", True)]


@dataclass
class InterruptConfig:
    """``interrupt:`` section."""

    enabled: bool = False
    tools: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> InterruptConfig:
        return cls(
            enabled=data.get("enabled", False),
            tools=data.get("tools", []),
        )

    def get_interrupt_map(self) -> Optional[Dict[str, bool]]:
        if not self.enabled:
            return None
        return {tool: True for tool in self.tools}


@dataclass
class LoggingConfig:
    """``logging:`` section."""

    level: str = "INFO"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> LoggingConfig:
        return cls(level=data.get("level", "INFO"))
