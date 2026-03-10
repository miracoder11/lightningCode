# Lightning Code

A Claude Code-like AI coding assistant built from scratch.

## 🚀 Quick Start

### 1. Install dependencies

```bash
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -e ".[dev]"
```

### 2. Configure API Key

```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### 3. Run

```bash
# Start interactive chat
lightning-code chat

# Run a single prompt
lightning-code run "Explain the project structure"

# List available tools
lightning-code tools
```

## 📁 Project Structure

```
lightning-code/
├── src/lightning_code/
│   ├── agent.py              # Core Agent loop
│   ├── provider.py           # Claude API provider
│   ├── tools.py              # Tool registry
│   ├── cli.py                # CLI interface
│   ├── context/              # Context management
│   │   ├── token_counter.py
│   │   ├── sliding_window.py
│   │   ├── compression.py
│   │   └── manager.py
│   ├── memory/               # Memory system
│   │   ├── project.py
│   │   ├── episodic.py
│   │   ├── semantic.py
│   │   └── manager.py
│   ├── security/             # Security system
│   │   ├── policy.py
│   │   ├── rules.py
│   │   ├── permission.py
│   │   ├── sandbox.py
│   │   └── audit.py
│   └── protocol/             # Communication protocols
│       ├── jsonrpc.py
│       ├── websocket.py
│       ├── stdio.py
│       └── http.py
├── extensions/
│   ├── vscode/               # VSCode extension
│   └── chrome/               # Chrome extension
└── tests/                    # 215 passing tests
```

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          CLI / Extensions                        │
├─────────────────────────────────────────────────────────────────┤
│                        Protocol Layer                            │
│         JSON-RPC │ WebSocket │ Stdio │ HTTP                     │
├─────────────────────────────────────────────────────────────────┤
│                         Agent Core                               │
│      Loop: Think → Act (Tools) → Observe → Respond              │
├─────────────────────────────────────────────────────────────────┤
│    Context Management    │    Memory System    │    Security    │
│    - Token Counter       │    - Project        │    - Policy    │
│    - Sliding Window      │    - Episodic       │    - Rules     │
│    - Compression         │    - Semantic       │    - Sandbox   │
├─────────────────────────────────────────────────────────────────┤
│                      Provider Layer                              │
│              Claude │ OpenAI │ Ollama │ ...                     │
└─────────────────────────────────────────────────────────────────┘
```

## 🔧 Available Tools

| Tool | Description |
|------|-------------|
| `read_file` | Read file contents with line numbers |
| `write_file` | Write content to a file |
| `edit_file` | Edit a file by replacing strings |
| `bash` | Execute bash commands |
| `glob` | Find files matching a pattern |
| `grep` | Search for patterns in files |

## 🧪 Running Tests

```bash
pytest tests/ -v
# 215 tests passing
```

## 📦 Implemented Features

| Phase | Components | Status |
|-------|------------|--------|
| 1. Core | Agent, Provider, Tools, CLI | ✅ |
| 2. Context | Token Counter, Sliding Window, Compression | ✅ |
| 3. Memory | Project, Episodic, Semantic Memory | ✅ |
| 4. Security | Policy, Rules, Permissions, Sandbox | ✅ |
| 5. Protocol | JSON-RPC, WebSocket, Stdio, HTTP | ✅ |
| 6. Extensions | VSCode, Chrome | ✅ |

## 📚 Key Concepts

### Agent Loop

```python
while not done:
    response = llm.chat(messages, tools)
    if response.tool_calls:
        results = execute_tools(response.tool_calls)
        messages.append(tool_results)
    else:
        return response.content
```

### Tool Use Protocol

```python
# LLM returns structured tool call
{
    "tool_calls": [{
        "id": "call_1",
        "name": "read_file",
        "args": {"file_path": "/src/main.py"}
    }]
}

# System executes and returns result
{
    "tool_call_id": "call_1",
    "content": "file contents..."
}
```

## 🔮 Future Enhancements

- Multi-provider support (OpenAI, Ollama)
- Project indexing with embeddings
- Docker-based sandbox
- More tools (web search, database)
- Team collaboration features

## 📖 Learning Resources

- [Anthropic API Documentation](https://docs.anthropic.com/)
- [Tool Use Guide](https://docs.anthropic.com/claude/docs/tool-use)
- [ReAct Paper](https://arxiv.org/abs/2210.03629)

## License

MIT