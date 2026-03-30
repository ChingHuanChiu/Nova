# Nova

<div align="center">

**A powerful Python framework for building intelligent AI agents with modular skills, multi-LLM support, and advanced memory management.**

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[Features](#-features) • [Installation](#-installation) • [Quick Start](#-quick-start) • [Documentation](#-documentation) • [Architecture](#-architecture)

</div>

---

## 🌟 Features

### 🤖 Multi-LLM Support
- **15+ LLM Providers**: Google Gemini, OpenAI GPT, Anthropic Claude, Groq, DeepSeek, Mistral, and more
- **Unified Interface**: Switch between providers with a simple configuration change
- **Local & Cloud**: Support for both cloud APIs (OpenAI, Anthropic) and local models (Ollama)

### 🧠 Advanced Memory System
- **Short-term Memory**: SQLite-based conversation persistence with LangGraph checkpointing
- **Long-term Memory**: Markdown knowledge files injected into system prompts
- **Auto-summarization**: Automatic conversation summarization to persistent storage
- **Thread Management**: Multi-threaded conversation tracking

### 🛠️ Extensible Tool System
- **Built-in Tools**: File operations, code execution, directory navigation, pattern search
- **MCP Integration**: Model Context Protocol support for external tool servers (stdio & SSE)
- **Custom Tools**: Easy integration of custom tools via LangChain StructuredTool interface

### 🎯 Modular Skills
- **Self-contained Packages**: Skills bundled with documentation and executable scripts
- **Auto-discovery**: Automatic skill loading from configured directories
- **Rich Library**: Pre-built skills for calculations, web search, and more
- **Easy Extension**: Simple structure for adding new skills

### 👥 Subagent Support
- **Specialized Agents**: Spawn child agents for specific tasks
- **Independent Configuration**: Each subagent can use different models and tools
- **Parallel Processing**: Handle complex workflows with distributed agents

### 🔒 Human-in-the-Loop (HITL)
- **Approval Workflows**: Require human approval for sensitive operations
- **Pause & Resume**: Interrupt execution and resume from saved state
- **Fine-grained Control**: Configure which tools require approval

### 📊 Token Management
- **Usage Tracking**: Monitor token consumption across conversations
- **Cost Estimation**: Track costs by provider and model
- **Budget Controls**: Set limits and alerts for token usage

---

## 📦 Installation

### Prerequisites
- Python 3.12 or higher
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Install with uv (Recommended)

```bash
# Clone the repository
git clone https://github.com/yourusername/nova.git
cd nova

# Install dependencies
uv sync

# Copy environment template
cp .env.example .env

# Edit .env and add your API keys
nano .env
```

### Install with pip

```bash
# Clone the repository
git clone https://github.com/yourusername/nova.git
cd nova

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .

# Copy environment template
cp .env.example .env

# Edit .env and add your API keys
nano .env
```

---

## 🚀 Quick Start

### 1. Configure Your Environment

Edit `.env` and add at least one LLM provider API key:

```bash
# Required: Choose at least one
GOOGLE_API_KEY=your_google_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

### 2. Basic Usage

```bash
# Start interactive chat
uv run python nova.py

# Run with specific task
uv run python nova.py "Analyze the log files in ./logs directory"

# Use different model
uv run python nova.py --model "openai:gpt-4o" "Write a Python script to parse CSV"
```

### 3. Python API

```python
from nova.agent import NovaDeepAgent
from nova.config import NovaConfig

# Load configuration
config = NovaConfig.from_yaml("nova/config/nova_config.yaml")

# Create agent
agent = NovaDeepAgent(
    model=config.get_agent_model(),
    tools=[],  # Add your tools here
    skills=config.get_virtual_skills()
)

# Run task
async def main():
    response = await agent.arun(
        "Create a data analysis script for sales.csv",
        thread_id="demo-thread"
    )
    print(response)

# Execute
import asyncio
asyncio.run(main())
```

---

## 📚 Documentation

### Configuration

Nova uses a YAML configuration file at `nova/config/nova_config.yaml`. See [Configuration Guide](nova/config/README.md) for detailed documentation.

**Quick Configuration Example:**

```yaml
agent:
  name: "nova"
  model: "google_genai:gemini-2.5-flash"
  max_iterations: 50

memory:
  short_term:
    enabled: true
    database_path: ".nova/memory.db"
  long_term:
    enabled: true
    knowledge_dir: ".nova/knowledge"

tools:
  mcp:
    enabled: true
    servers:
      - transport: stdio
        command: ["uv", "run", "python", "-m", "nova.mcp_services.server"]

skills:
  enabled: true
  directory: "skills"

logging:
  level: "INFO"
```

### Environment Variables

See [.env.example](.env.example) for all available environment variables.

**Core Variables:**
- `GOOGLE_API_KEY` - Google Gemini API key
- `OPENAI_API_KEY` - OpenAI API key
- `ANTHROPIC_API_KEY` - Anthropic Claude API key
- `NOVA_QDRANT_API_KEY` - Qdrant vector DB (optional)
- `NOVA_NEO4J_PASSWORD` - Neo4j graph DB (optional)

---

## 🏗️ Architecture

### Core Components

```
nova/
├── agent/              # Core agent implementation
│   ├── deep_agent.py   # Main agent class
│   ├── memory.py       # Memory management
│   ├── token.py        # Token tracking
│   └── formatter.py    # Event formatting
├── cli.py              # Command-line interface
├── config/             # Configuration management
│   ├── nova_config.yaml
│   ├── system_prompt.md
│   └── README.md
├── mcp_services/       # MCP server implementation
│   ├── server.py
│   ├── tools/          # MCP tools
│   └── db/             # Database providers
├── skills/             # Skill loader
├── store/              # Storage implementations
│   ├── sqlite_store.py # Conversation storage
│   └── file_store.py   # Knowledge storage
└── tools/              # Tool system
    └── mcp/            # MCP client
```

### Memory Architecture

Nova implements a dual-memory system inspired by human cognition:

- **Short-term Memory (Conversation Store)**
  - SQLite-backed persistence
  - LangGraph checkpointing
  - Thread-based organization
  - State snapshots for HITL

- **Long-term Memory (Knowledge Store)**
  - Markdown file storage
  - System prompt injection
  - Cross-session persistence
  - Auto-summarization

### Tool System

Nova uses a three-tier tool system:

1. **Built-in Tools**: Core file and execution tools from DeepAgent
2. **MCP Tools**: External tools via Model Context Protocol
3. **Skills**: Packaged automation workflows with documentation

---

## 🔧 Development

### Project Structure

```
nova/
├── nova/               # Main package
├── skills/             # Skill packages
├── tests/              # Test suite
├── .env.example        # Environment template
├── .gitignore
├── pyproject.toml      # Project metadata
├── nova.py             # Entry point
└── README.md
```

### Running Tests

```bash
# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/test_mcp_services.py

# Run with verbose output
uv run pytest -v -s
```

### Creating Custom Skills

1. Create skill directory structure:

```
skills/
└── my_skill/
    ├── SKILL.md                # Skill description
    ├── reference.md            # Optional documentation
    └── scripts/
        └── my_skill.py         # Executable script
```

2. Write `SKILL.md`:

```markdown
---
name: my_skill
description: Brief description of what this skill does
---

# My Skill

## When to use
- Describe when to use this skill

## Workflow
1. Step-by-step workflow

## Script
- Main script: `scripts/my_skill.py`

## Examples
- Usage examples
```

3. Add to configuration:

```yaml
skills:
  enabled: true
  directory: "skills"
```

### Adding MCP Tools

```yaml
tools:
  mcp:
    enabled: true
    servers:
      # STDIO transport
      - transport: stdio
        command: ["uvx", "your-mcp-server"]
        enabled: true
      
      # SSE transport
      - transport: sse
        url: "http://localhost:8080/sse"
        enabled: true
```

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## Acknowledgments

- Built on [DeepAgents](https://github.com/deepagents/deepagents) framework
- [LangChain](https://github.com/langchain-ai/langchain) for LLM orchestration
- [LangGraph](https://github.com/langchain-ai/langgraph) for agent graphs
- [FastMCP](https://github.com/jlowin/fastmcp) for Model Context Protocol

---

## 📞 Support

- 📖 [Documentation](nova/config/README.md)
- 🐛 [Issue Tracker](https://github.com/yourusername/nova/issues)
- 💬 [Discussions](https://github.com/yourusername/nova/discussions)

---

<div align="center">

**[⬆ Back to Top](#nova)**


</div>
