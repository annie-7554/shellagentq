# ShellAgentQ

> A smart CLI assistant powered by Claude AI. Ask questions, generate commands, review code, find bugs, run autonomous agents — all from your terminal.

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://python.org)
[![Claude API](https://img.shields.io/badge/Claude-API-orange.svg)](https://anthropic.com)
[![Tests](https://img.shields.io/badge/Tests-64%20passing-brightgreen.svg)]()
[![License](https://img.shields.io/badge/License-MIT-green.svg)]()

---

## What is ShellAgentQ?

ShellAgentQ (`saq`) is a command-line tool that brings AI directly into your terminal. Instead of switching to a browser to ask AI questions, look up commands, or debug errors — you just type `saq` and get instant answers.

**The problem:** Developers constantly context-switch between terminal and browser to Google errors, look up syntax, or ask AI for help.

**The solution:** `saq` keeps you in the terminal. One command, instant AI-powered answers.

```bash
# Got an error? Explain it instantly
$ python app.py 2>&1 | saq explain

# Forgot a command? Just describe what you want
$ saq do "find all files larger than 100MB"

# Need a code review? One command
$ saq skill run review-pr

# Want AI to explore your entire codebase?
$ saq agent "find all security issues in this project"
```

---

## Features at a Glance

| Command | What It Does |
|---------|-------------|
| `saq ask` | Ask any question, get an instant answer |
| `saq chat` | Multi-turn conversation with Claude |
| `saq explain` | Explain any error in plain English |
| `saq do` | Generate shell commands from English |
| `saq script` | Generate complete shell scripts |
| `saq review` | Analyze log files for problems |
| `saq commit` | Auto-generate git commit messages |
| `saq agent` | Autonomous AI agent that reads files, runs commands, searches the web |
| `saq skill` | Run/create reusable AI prompt templates |
| `saq install-shell` | Add shell hooks for automatic error detection |
| `saq config-show` | View current settings |

---

## Quick Start

### 1. Install

```bash
git clone https://github.com/YOUR_USERNAME/shellagentq.git
cd shellagentq
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Set your API key

Get one from [console.anthropic.com](https://console.anthropic.com) → API Keys

```bash
export ANTHROPIC_API_KEY=sk-ant-your-key-here
```

### 3. Try it

```bash
saq ask "what is a deadlock?"
```

### Optional: Make it permanent

Add to your `~/.zshrc` (or `~/.bashrc`):

```bash
export PATH="/path/to/shellagentq/.venv/bin:$PATH"
export ANTHROPIC_API_KEY=sk-ant-your-key-here
```

Then `saq` works from any directory, in any terminal session.

---

## Commands in Detail

### Ask — Quick Q&A

One question, one answer. No conversation, no setup.

```bash
saq ask "what does SIGPIPE mean"
saq ask "difference between mutex and semaphore"
saq ask "how does TCP three-way handshake work"
```

### Chat — Interactive Conversation

A back-and-forth conversation that remembers context.

```bash
$ saq chat
━━━━━━━━━━━━━━ ShellAgentQ Chat ━━━━━━━━━━━━━━
you › explain Python generators
saq › A generator is a function that uses yield...
you › give me an example with fibonacci
saq › Here's a fibonacci generator...
you › /exit
```

Chat commands: `/help`, `/clear` (reset history), `/exit` (quit)

### Explain — Error Explanation

Pipe any error and get a plain English explanation with a fix.

```bash
# Pipe directly
python app.py 2>&1 | saq explain

# Pass as argument
saq explain "TypeError: 'NoneType' object is not iterable"

# Read from file
saq explain --file error.log
```

### Do — Command Generation

Describe what you want in English, get the exact shell command.

```bash
saq do "find all .py files modified in the last 7 days"
saq do "compress this folder excluding node_modules" --run    # auto-execute
saq do "show disk usage sorted by size" --dry-run             # preview only
```

### Script — Script Generation

Generate complete, runnable shell scripts.

```bash
saq script "backup postgres database to S3 daily"
saq script "set up a new Python project with venv and git" --output setup.sh
```

### Agent — Autonomous AI Agent

The agent works independently — it reads your files, runs commands, searches the web, and figures things out step by step.

```bash
saq agent "find all TODO comments and summarize them"
saq agent "explain how authentication works in this project"
saq agent "find security vulnerabilities in src/"
saq agent "refactor the config module" --max-turns 20
```

**What the agent can do on its own:**

| Tool | Capability |
|------|-----------|
| Read | Open and read any file |
| Write | Create new files |
| Edit | Modify existing files |
| Bash | Run shell commands |
| Glob | Find files by pattern |
| Grep | Search code by content |
| WebSearch | Search the internet |
| WebFetch | Fetch web pages |

> Requires extra install: `pip install "shell-agent-q[agents]"` + [Claude Code CLI](https://claude.ai/code)

### Skills — Reusable AI Templates

Skills are pre-built AI prompts for common tasks. Run them with one command.

```bash
saq skill list                                        # see all available skills
saq skill run review-pr                               # review your staged changes
saq skill run find-bugs "src/"                        # scan for security issues
saq skill run write-tests src/config.py               # generate pytest tests
saq skill run explain-codebase "focus on the AI layer" # explain architecture
```

#### Built-in Skills

| Skill | What It Does | How It Works |
|-------|-------------|-------------|
| **review-pr** | Code review with severity ratings | Reads your `git diff`, finds bugs, suggests fixes |
| **find-bugs** | Security audit | Scans for injection, secrets, race conditions, leaks |
| **write-tests** | Test generation | Reads a Python file, generates full pytest suite |
| **explain-codebase** | Architecture explainer | Agent explores your project, writes a full breakdown |

#### Create Your Own Skill

```bash
saq skill create my-skill
```

This creates `~/.shellagentq/skills/my-skill.yaml`:

```yaml
name: my-skill
description: "What this skill does"
system: |
  You are a helpful expert assistant.
prompt: |
  {input}
input:
  from: stdin
agent:
  enabled: false
```

Edit the YAML, then run: `saq skill run my-skill`

---

## How It Works

### Command Flow

```mermaid
flowchart TD
    A[You type a command] --> B[CLI - Typer parses input]
    B --> C{Which command?}
    C --> D[ask / chat / explain / do / script / review / commit]
    C --> E[agent]
    C --> F[skill]
    D --> G[Claude API - streams response]
    F --> G
    G --> H[Terminal - Rich markdown output]
    E --> I[Agent SDK]
    I --> J[Claude decides what to do]
    J --> K[Read files]
    J --> L[Run commands]
    J --> M[Search web]
    K --> N{Done?}
    L --> N
    M --> N
    N -- No --> J
    N -- Yes --> H
```

### Agent Loop

```mermaid
flowchart LR
    A[Your task] --> B[Claude thinks]
    B --> C[Uses tools]
    C --> D[Gets results]
    D --> B
    D --> E[Final answer]
```

---

## Tech Stack

| Technology | What It Does In This Project |
|-----------|---------------------------|
| **Python 3.11** | Core language |
| **Anthropic SDK** | Connects to Claude API — streaming responses, tool use loops |
| **Typer** | CLI framework — commands, arguments, options, help text |
| **Rich** | Beautiful terminal output — markdown, tables, spinners, syntax highlighting |
| **SQLite** | Stores command patterns and session history locally |
| **PyYAML** | Parses skill template files |
| **anyio** | Bridges async agent SDK with sync CLI commands |
| **claude-agent-sdk** | Powers autonomous agents (optional dependency) |

---

## Project Structure

```
shellagentq/
│
├── src/shell_agent_q/
│   │
│   ├── cli.py                  # Entry point — all 11 commands defined here
│   ├── config.py               # Settings: API key, model, paths
│   │
│   ├── ai/                     # AI layer
│   │   ├── assistant.py        # ClaudeAssistant — streaming + tool use loops
│   │   ├── context.py          # Captures shell history, OS, cwd for context
│   │   └── tools.py            # Tool definitions + safety blocklist
│   │
│   ├── features/               # One file per command
│   │   ├── ask.py              # saq ask
│   │   ├── chat.py             # saq chat (REPL with /help, /clear, /exit)
│   │   ├── cmd_generator.py    # saq do + saq commit
│   │   ├── error_explainer.py  # saq explain
│   │   ├── log_analyzer.py     # saq review
│   │   ├── script_builder.py   # saq script
│   │   └── workflow_memory.py  # SQLite memory for patterns + sessions
│   │
│   ├── agents/                 # Autonomous agent system
│   │   └── runner.py           # AgentRunner — drives claude-agent-sdk
│   │
│   ├── skills/                 # Plugin system
│   │   ├── schema.py           # SkillDefinition dataclass
│   │   ├── loader.py           # Finds builtin + user skills
│   │   ├── executor.py         # Resolves input, builds prompt, runs skill
│   │   └── builtin/            # 4 built-in YAML skill templates
│   │
│   ├── output/                 # Terminal display
│   │   ├── streaming.py        # Live markdown streaming as tokens arrive
│   │   └── rich_formatter.py   # Panels, tables, error/success messages
│   │
│   └── shell_integration.py    # Installs hooks into zsh/bash
│
├── tests/                      # 64 tests
├── pyproject.toml              # Package config + dependencies
└── README.md
```

---

## Testing

```bash
# Run all 64 tests
.venv/bin/pytest tests/ -v

# Run a specific test file
.venv/bin/pytest tests/test_skills.py -v

# Run with coverage
.venv/bin/pytest tests/ --cov=shell_agent_q
```

Tests cover: config loading, terminal context capture, tool dispatch + safety, all features, skill schema + loader + executor, and agent runner.

---

## Safety

ShellAgentQ includes a safety layer that **blocks dangerous commands** from being auto-executed:

- `rm -rf` and recursive deletes
- `sudo` commands
- `mkfs`, `dd`, format operations
- `chmod 777` and overly permissive modes
- Pipe to shell (`curl | sh`)

The blocklist is in `src/shell_agent_q/ai/tools.py`.

---

## Configuration

ShellAgentQ uses one environment variable:

```bash
export ANTHROPIC_API_KEY=sk-ant-your-key-here
```

Config is stored at `~/.shellagentq/config.json` (auto-created on first run).

| Setting | Default | Description |
|---------|---------|-------------|
| `model` | `claude-opus-4-6` | Claude model to use |
| `max_tokens` | `4096` | Max response length |
| `history_lines` | `50` | Shell history lines for context |
| `auto_run` | `false` | Auto-execute generated commands |

---

## Requirements

- Python 3.11+
- Anthropic API key ([get one here](https://console.anthropic.com))
- For agents: Claude Code CLI + `pip install "shell-agent-q[agents]"`

---

## License

MIT

---

Built with the [Claude API](https://anthropic.com) by Annie.
