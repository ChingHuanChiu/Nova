# Nova Configuration Reference

Complete guide for configuring Nova through `nova_config.yaml`.

**Quick Links:** [Agent](#agent) • [Memory](#memory) • [Tools](#tools) • [Skills](#skills) • [Subagents](#subagents) • [Interrupt](#interrupt) • [Logging](#logging)

---

## Overview

Nova uses a YAML configuration file located at `nova/config/nova_config.yaml`. All file paths in the configuration are relative to the **project root directory** (where you run Nova from), except where explicitly noted.

---

## Agent

Core agent settings including the LLM model, system prompt, and execution parameters.

```yaml
agent:
  name: "nova"
  model: "google_genai:gemini-2.5-flash"
  system_prompt_file: "system_prompt.md"
  debug: false
  max_iterations: 50
```

### Configuration Options

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | `string` | `"nova"` | Display name for the agent |
| `model` | `string` | `"google_genai:gemini-2.5-flash"` | LLM model specification (see [Model Providers](#model-providers)) |
| `system_prompt_file` | `string` | `"system_prompt.md"` | System prompt file path (relative to **config directory**) |
| `debug` | `boolean` | `false` | Enable verbose LangGraph logging for debugging |
| `max_iterations` | `integer` | `50` | Maximum agent loop iterations before timeout |

### Max Iterations

Each tool-call cycle consumes **2 iterations** (one for planning, one for execution), so `max_iterations: 50` allows approximately **25 tool rounds**. Can be overridden per execution:

```python
await agent.arun("task description", max_iterations=100)
```

### Model Providers

Nova supports multiple LLM providers through LangChain's `init_chat_model()` format: `"provider:model_name"`

**Commercial APIs:**

| Provider | Example Format | Required Package | Environment Variable |
|----------|----------------|------------------|---------------------|
| **Google Gemini** | `google_genai:gemini-2.5-flash` | `langchain-google-genai` | `GOOGLE_API_KEY` |
| **Anthropic Claude** | `anthropic:claude-sonnet-4-5-20250929` | `langchain-anthropic` | `ANTHROPIC_API_KEY` |
| **OpenAI GPT** | `openai:gpt-4o` | `langchain-openai` | `OPENAI_API_KEY` |
| **DeepSeek** | `deepseek:deepseek-chat` | `langchain-deepseek` | `DEEPSEEK_API_KEY` |
| **Groq** | `groq:llama-3.3-70b-versatile` | `langchain-groq` | `GROQ_API_KEY` |
| **Mistral AI** | `mistralai:mistral-large-latest` | `langchain-mistralai` | `MISTRAL_API_KEY` |
| **xAI Grok** | `xai:grok-3` | `langchain-xai` | `XAI_API_KEY` |
| **Cohere** | `cohere:command-r-plus` | `langchain-cohere` | `COHERE_API_KEY` |
| **Perplexity** | `perplexity:sonar-pro` | `langchain-perplexity` | `PPLX_API_KEY` |

**Cloud Platforms:**

| Provider | Example Format | Required Package | Credentials |
|----------|----------------|------------------|-------------|
| **Azure OpenAI** | `azure_openai:gpt-4o` | `langchain-openai` | Azure connection config |
| **AWS Bedrock** | `bedrock_converse:anthropic.claude-v2` | `langchain-aws` | AWS credentials |
| **Google Vertex AI** | `google_vertexai:gemini-pro` | `langchain-google-vertexai` | GCP service account |
| **NVIDIA NIM** | `nvidia:meta/llama3-70b-instruct` | `langchain-nvidia-ai-endpoints` | `NVIDIA_API_KEY` |

**Open Source / Self-Hosted:**

| Provider | Example Format | Required Package | Notes |
|----------|----------------|------------------|-------|
| **Ollama** | `ollama:llama3` | `langchain-ollama` | Local inference, no API key needed |
| **HuggingFace** | `huggingface:meta-llama/Llama-2-70b` | `langchain-huggingface` | Requires `HF_TOKEN` |
| **Fireworks AI** | `fireworks:accounts/fireworks/models/llama-v3-70b` | `langchain-fireworks` | `FIREWORKS_API_KEY` |
| **Together AI** | `together:meta-llama/Meta-Llama-3-70B` | `langchain-together` | `TOGETHER_API_KEY` |

---

## Memory

Nova provides two memory systems: short-term (conversation history) and long-term (persistent knowledge).

### Short-Term Memory

Conversation state persistence using SQLite and LangGraph checkpointer. Enables resuming conversations and maintaining context across sessions.

```yaml
memory:
  short_term:
    enabled: true
    database_path: ".nova/memory.db"
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | `boolean` | `true` | Enable conversation state persistence |
| `database_path` | `string` | `".nova/memory.db"` | SQLite database file location |

**Benefits:**
- Resumes interrupted conversations
- Required for Human-in-the-Loop (HITL) interrupts
- Tracks conversation threads and state

### Long-Term Memory

Knowledge files injected into the system prompt on **every LLM call**. Use for persistent context that should always be available to the agent.

```yaml
memory:
  long_term:
    enabled: true
    auto_save: true
    knowledge_dir: ".nova/knowledge"
    files:
      - ".nova/knowledge/AGENT.md"
      - ".nova/knowledge/MEMORY.md"
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | `boolean` | `true` | Enable long-term knowledge injection |
| `auto_save` | `boolean` | `true` | Auto-summarize conversation to MEMORY.md on exit |
| `knowledge_dir` | `string` | `".nova/knowledge"` | Directory for knowledge files |
| `files` | `list[string]` | `[]` | Specific knowledge files to load into system prompt |

**What to Store:**

✅ **Good for long-term memory:**
- Project architecture and design decisions
- Coding standards and conventions
- Common workflows and procedures
- User preferences and guidelines
- Safety rules and boundaries

❌ **Avoid:**
- Temporary task details (use short-term memory)
- Large code listings (provide via context)
- Frequently changing information ⚠️ **Warning:** Knowledge files consume tokens on **every** LLM call. Keep them concise and focused.

---

## Tools

External tools and services that extend the agent's capabilities.

### MCP Servers

Model Context Protocol (MCP) integration for external tool servers. Supports both stdio and SSE transport methods.

```yaml
tools:
  mcp:
    enabled: true
    servers:
      - transport: stdio
        command: ["uv", "run", "python", "-m", "nova.mcp_services.server", "--transport", "stdio"]
        enabled: true
      - transport: sse
        url: "http://localhost:8000/sse"
        enabled: false
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | `boolean` | `false` | Enable MCP tool loading |
| `servers` | `list` | `[]` | List of MCP server configurations |

**Server Configuration Options:**

**STDIO Transport:**
```yaml
- transport: stdio
  command: ["uvx", "my-mcp-server"]
  enabled: true
  timeout: 30          # optional, seconds
  max_retries: 3       # optional
```

**SSE Transport:**
```yaml
- transport: sse
  url: "http://localhost:8080/sse"
  enabled: true
  headers:             # optional
    Authorization: "Bearer your_token"
  timeout: 30
```

---

## Skills

Skills are self-contained tools packaged as directories with documentation and executable scripts. Nova automatically discovers and loads skills from the configured directory.

```yaml
skills:
  enabled: false
  directory: "skills"
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | `boolean` | `false` | Enable skill loading |
| `directory` | `string` | `"skills"` | Root directory for skill packages |

### Skill Structure

Each skill must follow this structure:

```
skills/
└── calculate/
    ├── SKILL.md              # Required: Skill description for the agent
    ├── reference.md          # Optional: Additional documentation
    └── scripts/
        └── calculate.py      # Required: Executable script
```

**SKILL.md Example:**
```markdown
# Calculate

Performs mathematical calculations and evaluates expressions.

## Usage
Call this skill with a mathematical expression to evaluate.

## Examples
- "2 + 2"
- "sqrt(16)"
- "sin(pi/2)"
```

The agent reads `SKILL.md` to understand when and how to use the skill.

---

## Subagents

Spawn specialized child agents for specific tasks. Each subagent has its own configuration, tools, and can use a different model.

```yaml
subagents:
  enabled: false
  agents: []
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | `boolean` | `false` | Enable subagent spawning |
| `agents` | `list` | `[]` | List of subagent configurations |

### Subagent Configuration

```yaml
subagents:
  enabled: true
  agents:
    - name: "researcher"
      description: "Searches the web and synthesizes information"
      prompt: "You are a research assistant. Be thorough and cite sources."
      model: "openai:gpt-4o"           # optional, defaults to parent model
      tools: ["web_search", "read_url"] # optional, defaults to parent tools
      
    - name: "code_reviewer"
      description: "Reviews code for quality and best practices"
      prompt: "You are a senior code reviewer. Focus on correctness and maintainability."
      model: "anthropic:claude-sonnet-4"
```

**Use Cases:**
- Delegating specialized research tasks
- Parallel processing of subtasks
- Isolating sensitive operations
- Using different models for different capabilities

---

## Interrupt

Human-in-the-Loop (HITL) capability that pauses agent execution for human approval before executing specified tools.

```yaml
interrupt:
  enabled: false
  tools: []
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `enabled` | `boolean` | `false` | Enable HITL interrupts |
| `tools` | `list[string]` | `[]` | Tool names requiring human approval |

### How It Works

1. Agent plans to call a tool listed in `interrupt.tools`
2. Execution pauses and raises `GraphInterrupt`
3. State is saved to the checkpointer (SQLite)
4. Human reviews the planned action
5. Human responds: **approve**, **edit**, or **reject**
6. Execution resumes from the saved state

**Requirements:**
- Short-term memory must be enabled (`memory.short_term.enabled: true`)
- Agent must have a valid checkpointer

### Example Configuration

Require approval for potentially dangerous operations:

```yaml
interrupt:
  enabled: true
  tools:
    - "execute"        # Shell command execution
    - "write_file"     # File write operations
    - "edit_file"      # File modifications
    - "delete_file"    # File deletions
```

**Available Tool Names** (from DeepAgent):
- `execute` - Shell command execution
- `write_file` - Create/overwrite files
- `edit_file` - Modify existing files
- `read_file` - Read file contents
- `ls` - List directory contents
- `glob` - Pattern-based file search
- `grep` - Text search in files
- `task` - Task management
- `write_todos` - Todo list updates

---

## Logging

Configure log output verbosity for debugging and monitoring.

```yaml
logging:
  level: "INFO"
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `level` | `string` | `"INFO"` | Python logging level |

**Available Levels:**
- `DEBUG` - Detailed diagnostic information
- `INFO` - General informational messages (recommended)
- `WARNING` - Warning messages only
- `ERROR` - Error messages only
- `CRITICAL` - Critical errors only

---

## Complete Configuration Example

```yaml
agent:
  name: "nova"
  model: "google_genai:gemini-2.5-flash"
  system_prompt_file: "system_prompt.md"
  debug: false
  max_iterations: 50

memory:
  short_term:
    enabled: true
    database_path: ".nova/memory.db"
  
  long_term:
    enabled: true
    auto_save: true
    knowledge_dir: ".nova/knowledge"
    files:
      - ".nova/knowledge/AGENT.md"
      - ".nova/knowledge/MEMORY.md"

tools:
  mcp:
    enabled: true
    servers:
      - transport: stdio
        command: ["uv", "run", "python", "-m", "nova.mcp_services.server", "--transport", "stdio"]
        enabled: true

skills:
  enabled: false
  directory: "skills"

subagents:
  enabled: false
  agents: []

interrupt:
  enabled: false
  tools: []

logging:
  level: "INFO"
```

---

## Environment Variables

Configuration values can reference environment variables. See [.env.example](../../.env.example) for required API keys and database credentials.

**Required for Different Providers:**
- Gemini: `GOOGLE_API_KEY`
- OpenAI: `OPENAI_API_KEY`
- Claude: `ANTHROPIC_API_KEY`
- Qdrant: `NOVA_QDRANT_API_KEY` (for cloud instances)
- Neo4j: `NOVA_NEO4J_PASSWORD`
