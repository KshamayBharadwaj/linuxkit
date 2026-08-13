# LinuxKit

**LinuxKit** is a beginner-friendly [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server that gives AI coding assistants practical tools for **Linux system monitoring** and **directory management**.

Instead of dumping raw terminal output, every tool returns structured JSON with a plain-English `summary`, detailed `data`, and optional `warnings` — so OpenCode, Cursor, Claude Code, or Codex can explain what's happening and suggest what to do next.

---

## Why LinuxKit?

If you're learning Linux or managing your own machine, you often need to:

- Check whether the system is healthy (CPU, RAM, disk)
- See which processes are hogging resources
- Create, move, or clean up folders
- Organize a messy Downloads directory

LinuxKit wraps these tasks as safe, structured MCP tools an AI can call for you — no memorizing `top`, `df`, or `find` flags required.

---

## Features

### System monitoring

| Tool | Description |
|------|-------------|
| `get_system_overview` | Snapshot: hostname, uptime, load average, CPU count, memory and root disk usage |
| `get_cpu_usage` | Total and per-core CPU percentage |
| `get_memory_usage` | RAM and swap usage with human-readable sizes |
| `get_disk_usage` | All mounted partitions with used/free space |
| `list_top_processes` | Top processes sorted by CPU or memory |

### Directory management

| Tool | Description |
|------|-------------|
| `list_directory` | List files and folders with size, type, and modified date |
| `create_directory` | Create a directory (optionally with parent paths) |
| `rename_path` | Rename a file or folder in place |
| `move_path` | Move a file or folder to a new location |
| `delete_path` | Delete a file or directory (optional recursive delete) |
| `get_path_info` | Size, file counts, and extension breakdown for a folder |

### Directory organizing

| Tool | Description |
|------|-------------|
| `analyze_directory` | Extension counts, category buckets, age breakdown, largest files, duplicate hints |
| `organize_directory` | Sort files into subfolders by rule (`by_extension`, `by_date`, `flatten`) |

---

## Architecture

```
linuxkit/
├── linuxkit/
│   ├── server.py        # FastMCP entry point — registers all tools
│   ├── config.py        # Loads config.yaml / LINUXKIT_CONFIG
│   ├── auth.py          # Path allowlist and blocklist enforcement
│   ├── models.py        # ToolResult schema (summary + data + warnings)
│   └── tools/
│       ├── monitor.py   # psutil-based system stats
│       ├── directories.py
│       └── organize.py
├── config.example.yaml  # Template — copy to config.yaml
└── pyproject.toml
```

Every file operation passes through `auth.py`. System paths (`/etc`, `/usr`, `/bin`, …) are blocked by default. Only paths under your configured `allowed_paths` can be modified.

---

## Requirements

- Python 3.10+
- Linux (uses `psutil` and standard filesystem APIs)
- An MCP-compatible client (OpenCode, Cursor, Claude Code, Codex, etc.)

---

## Installation

```bash
git clone <your-repo-url>
cd linuxkit

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

cp config.example.yaml config.yaml   # customize allowed paths
```

Verify the server starts:

```bash
linuxkit   # runs the MCP server over stdio
```

---

## Configuration

Copy `config.example.yaml` to `config.yaml` and edit for your machine:

```yaml
allowed_paths:
  - /home/youruser
  - /path/to/projects

blocked_paths:
  - /
  - /etc
  - /usr
  - /bin
  - /sbin
  - /var
  - /sys
  - /proc

max_tree_depth: 8      # max recursion depth for list_directory
max_list_entries: 500  # cap on entries returned per listing
```

Set `LINUXKIT_CONFIG` to point at a custom config file if needed.

**Safety rules:**

- Paths under `blocked_paths` are always denied for writes (and blocked reads where applicable).
- Writes require the target to fall under an `allowed_paths` entry.
- Reads under your home directory are permitted for monitoring and listing even if not explicitly listed.

---

## Connect to your AI client

### OpenCode

Add to `~/.config/opencode/opencode.json` or project `opencode.json`:

```json
{
  "mcp": {
    "linuxkit": {
      "type": "local",
      "command": ["/absolute/path/to/linuxkit/.venv/bin/linuxkit"],
      "enabled": true,
      "environment": {
        "LINUXKIT_CONFIG": "/absolute/path/to/linuxkit/config.yaml"
      }
    }
  }
}
```

Verify: `opencode mcp list`

### Cursor

Add to `~/.cursor/mcp.json` or `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "linuxkit": {
      "command": "/absolute/path/to/linuxkit/.venv/bin/linuxkit",
      "args": [],
      "env": {
        "LINUXKIT_CONFIG": "/absolute/path/to/linuxkit/config.yaml"
      }
    }
  }
}
```

Reload Cursor and check **Settings → MCP**.

### Claude Code

Add to project `.mcp.json`:

```json
{
  "mcpServers": {
    "linuxkit": {
      "type": "stdio",
      "command": "/absolute/path/to/linuxkit/.venv/bin/linuxkit",
      "args": [],
      "env": {
        "LINUXKIT_CONFIG": "/absolute/path/to/linuxkit/config.yaml"
      }
    }
  }
}
```

### Codex (VS Code)

Add to `~/.codex/config.toml`:

```toml
[mcp_servers.linuxkit]
command = "/absolute/path/to/linuxkit/.venv/bin/linuxkit"
args = []
enabled = true

[mcp_servers.linuxkit.env]
LINUXKIT_CONFIG = "/absolute/path/to/linuxkit/config.yaml"
```

---

## Example prompts

Once connected, ask your AI assistant:

| Prompt | Tool used |
|--------|-----------|
| "Show me my system health" | `get_system_overview` |
| "What's using the most CPU right now?" | `list_top_processes` |
| "How much disk space do I have left?" | `get_disk_usage` |
| "List the files in my Downloads folder" | `list_directory` |
| "Analyze my Downloads folder — what's taking up space?" | `analyze_directory` |
| "Organize Downloads by file type (dry run first)" | `organize_directory` with `dry_run=true` |
| "Create a folder called Projects/2026" | `create_directory` |

### Organize rules

`organize_directory` supports three rules:

| Rule | Behavior |
|------|----------|
| `by_extension` | Moves files into category folders: `Images/`, `Documents/`, `Videos/`, `Code/`, `Other/`, … |
| `by_date` | Moves files into `YYYY/MM/` subfolders based on modification time |
| `flatten` | Moves all nested files up to the target directory root |

Always run with `dry_run=true` first to preview moves before executing.

---

## Tool response format

Every tool returns JSON like:

```json
{
  "tool": "get_system_overview",
  "summary": "kshamay-linux — uptime 1:42:03, CPU load 2.47, memory 61% used, disk 64% used.",
  "data": { "...": "..." },
  "warnings": []
}
```

The AI reads `summary` first, then digs into `data` for details.

---

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Lint
ruff check linuxkit/

# Smoke test in Python
python -c "from linuxkit.tools.monitor import get_system_overview; print(get_system_overview().summary)"
```

### Project layout for contributors

| Module | Responsibility |
|--------|----------------|
| `linuxkit/config.py` | YAML config loading |
| `linuxkit/auth.py` | Path authorization |
| `linuxkit/tools/monitor.py` | System stats via psutil |
| `linuxkit/tools/directories.py` | CRUD filesystem operations |
| `linuxkit/tools/organize.py` | Analysis and bulk organizing |
| `linuxkit/server.py` | MCP tool registration |

---

## Related projects

LinuxKit is designed to pair with **[Pingvin](../pingvin/)** — a separate MCP server focused on cybersecurity (port scanning, secret detection, TLS checks, dependency audits). Use LinuxKit for everyday system and file tasks; use Pingvin for security health checks.

---

## License

MIT — see [LICENSE](LICENSE).
