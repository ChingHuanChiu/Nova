from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

from nova.common.models import MCPClientConfig
from nova.config.mcp_services_config import McpServicesConfig
from nova.config.sections import (
    AgentConfig,
    MemoryConfig,
    ToolsConfig,
    SkillsConfig,
    SubagentConfig,
    InterruptConfig,
    LoggingConfig,
)


class NovaConfig:
    """Configuration loader and coordinator for Nova Agent.

    Loads a YAML file and delegates each section to a typed sub-config
    dataclass.  ``NovaConfig`` itself only owns path resolution and
    cross-section helpers.

    Path Resolution:
        All paths in the YAML config are resolved relative to ``project_root``
        (defaults to the current working directory).  The only exception is
        ``agent.system_prompt_file`` which is resolved relative to the config
        directory (next to the YAML file).
    """

    def __init__(
        self,
        config_path: Optional[str] = None,
        project_root: Optional[str] = None,
    ) -> None:
        if config_path is None:
            config_dir = Path(__file__).parent
            config_path = str(config_dir / "nova_config.yaml")

        self.config_path = Path(config_path)
        self.config_dir = self.config_path.parent
        self.project_root = Path(project_root) if project_root else Path.cwd()

        # Raw dict kept for the generic get() escape-hatch
        self._raw: Dict[str, Any] = {}

        # Typed sub-configs
        self.agent: AgentConfig = AgentConfig()
        self.memory: MemoryConfig = MemoryConfig()
        self.tools: ToolsConfig = ToolsConfig()
        self.skills: SkillsConfig = SkillsConfig()
        self.subagents: SubagentConfig = SubagentConfig()
        self.interrupt: InterruptConfig = InterruptConfig()
        self.logging: LoggingConfig = LoggingConfig()
        self.mcp_services: McpServicesConfig = McpServicesConfig()

        self.load()

    def load(self) -> None:
        """Load (or reload) configuration from the YAML file."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            self._raw = yaml.safe_load(f) or {}

        self.agent = AgentConfig.from_dict(
            self._raw.get("agent", {}), self.config_dir
        )
        self.memory = MemoryConfig.from_dict(self._raw.get("memory", {}))
        self.tools = ToolsConfig.from_dict(self._raw.get("tools", {}))
        self.skills = SkillsConfig.from_dict(self._raw.get("skills", {}))
        self.subagents = SubagentConfig.from_dict(self._raw.get("subagents", {}))
        self.interrupt = InterruptConfig.from_dict(self._raw.get("interrupt", {}))
        self.logging = LoggingConfig.from_dict(self._raw.get("logging", {}))
        self.mcp_services = McpServicesConfig.from_dict(self._raw.get("mcp_services", {}))

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get a raw config value via dot-notation path."""
        keys = key_path.split(".")
        value: Any = self._raw
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def get_agent_name(self) -> str:
        return self.agent.name

    def get_agent_model(self) -> Optional[str]:
        return self.agent.model

    def is_debug(self) -> bool:
        return self.agent.debug

    def get_max_iterations(self) -> int:
        return self.agent.max_iterations

    def get_system_prompt(self) -> Optional[str]:
        return self.agent.get_system_prompt()

    def is_memory_enabled(self) -> bool:
        return self.memory.short_term_enabled

    def get_resolved_memory_db_path(self) -> str:
        return str(self._resolve(self.memory.database_path))

    def get_resolved_knowledge_dir(self) -> str:
        return str(self._resolve(self.memory.knowledge_dir))

    def is_long_term_auto_save_enabled(self) -> bool:
        return self.memory.long_term_enabled and self.memory.long_term_auto_save

    def get_virtual_long_term_files(self) -> List[str]:
        if not self.memory.long_term_enabled:
            return []
        existing: List[str] = []
        for fp in self.memory.long_term_files:
            path = self._resolve(fp)
            if path.exists() and path.is_file():
                existing.append(self._to_virtual(str(path)))
        return existing

    def is_mcp_enabled(self) -> bool:
        return self.tools.mcp_enabled

    def get_mcp_configs(self) -> List[MCPClientConfig]:
        return self.tools.get_mcp_configs()

    def are_skills_enabled(self) -> bool:
        return self.skills.enabled

    def get_virtual_skills(self) -> List[str]:
        if not self.skills.enabled or not self.skills.directory:
            return []
        p = self._resolve(self.skills.directory.strip())
        if p.exists() and p.is_dir():
            return [self._to_virtual(str(p))]
        return []

    def are_subagents_enabled(self) -> bool:
        return self.subagents.enabled

    def get_subagent_configs(self) -> List[Dict[str, Any]]:
        return self.subagents.get_enabled_agents()
    
    def get_interrupt_config(self) -> Optional[Dict[str, bool]]:
        return self.interrupt.get_interrupt_map()

    def _resolve(self, raw_path: str) -> Path:
        """Resolve a path relative to *project_root*.  Absolute paths pass through."""
        p = Path(raw_path)
        if p.is_absolute():
            return p
        return (self.project_root / p).resolve()

    def _to_virtual(self, raw_path: str) -> str:
        """Convert to a POSIX virtual path for ``LocalShellBackend(virtual_mode=True)``."""
        p = Path(raw_path)
        if p.is_absolute():
            try:
                return "/" + str(p.relative_to(self.project_root))
            except ValueError:
                return raw_path
        return "/" + raw_path.lstrip("/")