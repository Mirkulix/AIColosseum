# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project: SwarmDash

Dashboard for Claude Code Agent Swarms with both a Terminal TUI and Qt6 Desktop GUI. Watches `~/.claude/teams/` and `~/.claude/tasks/` directories to visualize agent activity in real-time. No API keys required — purely file-based observation.

## Commands

```bash
# Install dependencies
uv sync

# Run the dashboard (TUI)
uv run swarmdash watch [TEAM_NAME]

# List all running Claude Code sessions
uv run swarmdash sessions

# Launch the Qt6 Desktop GUI
uv run swarmdash gui [TEAM_NAME]

# List all active teams
uv run swarmdash list-teams

# Run tests
uv run pytest
uv run pytest tests/test_models.py -v          # single test file
uv run pytest tests/test_watcher.py::test_load_team -v  # single test

# Lint
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

## Architecture

```
Two data paths (NO stdout parsing):

1. Session Discovery:   ps aux + /proc/{pid}/cwd + ~/.claude/projects/  ──→ Session list
2. Team/Swarm Details:  ~/.claude/teams/ + ~/.claude/tasks/              ──→ Agent/Task details

Both feed into:  Watcher ──→ State Store ──→ TUI or Qt GUI
```

### Core Components

- **`watcher.py`** — `SwarmWatcher` handles both session discovery (`discover_sessions()` via `ps` + `/proc` + JSONL matching) and team/task loading from JSON files. Uses `watchfiles` for filesystem monitoring.
- **`state.py`** — `SwarmState` holds sessions, team, tasks, and messages in memory. Refreshes from disk on timer. Derives agent status from task ownership.
- **`models.py`** — Pydantic models (`Session`, `Team`, `Agent`, `Task`, `InboxMessage`) matching Claude Code's file formats. Uses `Field(alias=...)` for camelCase JSON keys.
- **`cli.py`** — Typer CLI with `watch`, `sessions`, `list-teams`, and `gui` commands.

### TUI (Textual)

- **`app.py`** — Textual `App` with tab-based navigation: Tab 1 = Sessions, Tab 2 = Swarm. Keys: `1`/`2` switch tabs.
- **`views/`** — `SessionsView`, `SessionDetailView`, `SwarmView`, `DetailView`, `SwarmStatusBar`.

### Qt6 GUI (PySide6)

- **`qt/main.py`** — Entry point `run_gui()`. Wires data bridge, window, and panels.
- **`qt/data_bridge.py`** — `SwarmDataBridge(QObject)` with QTimer (2s). Wraps `SwarmState`, emits Qt signals: `sessions_updated`, `team_updated`, `teams_discovered`, `status_updated`.
- **`qt/main_window.py`** — `SwarmDashWindow(QMainWindow)` with sidebar navigation (VS Code-style activity bar), `QStackedWidget` content, status bar.
- **`qt/theme.py`** — Full dark theme QSS stylesheet (Fusion base + custom palette).
- **`qt/widgets/`** — UI panels:
  - `sessions_panel.py` — Session table + `SessionDetailPanel` splitter
  - `session_detail.py` — Process info, resources, team, first prompt cards
  - `team_view.py` — Composite view: team selector + agent cards + task board + agent detail navigation
  - `team_panel.py` — Agent cards with color strips and status badges
  - `task_board.py` — Kanban 3-column board (Pending | In Progress | Completed)
  - `agent_detail.py` — Agent info, tasks, and messages sections

### Claude Code Data Formats (verified against live system)

**Primary sources (MVP):**

Team config at `~/.claude/teams/{name}/config.json`:
- `members[]`: array of agents with `agentId`, `name`, `agentType`, `model`, `color`, `joinedAt`, `cwd`, `backendType`
- `backendType: "in-process"` means agents share the lead's Node.js process (no separate PID)

Task files at `~/.claude/tasks/{name}/{id}.json`:
- Fields: `id`, `subject`, `description`, `activeForm`, `status` (pending/in_progress/completed), `blocks[]`, `blockedBy[]`, `owner`
- Tasks with `metadata._internal: true` are system-generated and should be filtered out

Inboxes at `~/.claude/teams/{name}/inboxes/{agent}.json`:
- Array of messages with `from`, `text` (may contain JSON), `timestamp`, `color`, `read`

**Rich sources (Phase 2):**

Session JSONL at `~/.claude/projects/{project-path}/{session-id}.jsonl`:
- Append-only log of all events: `type` (user/assistant/progress/system), tool_use blocks, `teamName`

Subagent JSONL at `~/.claude/projects/{project-path}/{session-id}/subagents/agent-{hash}.jsonl`:
- Per-agent conversation log with `isSidechain: true`, `agentId`, model info

## Tech Stack

- **Python 3.11+** with `uv` for package management
- **PySide6 (Qt6)** for desktop GUI (dark theme, sidebar, kanban board)
- **Textual** for TUI (async-native, CSS styling, rich widgets)
- **watchfiles** for filesystem monitoring (inotify on Linux)
- **Pydantic v2** for data models and JSON validation
- **Typer** for CLI
- **pytest** for testing

## Key Design Decisions

1. **File-watching over stdout parsing**: Claude Code writes structured JSON to `~/.claude/`. This is stable and decoupled from the Claude process, unlike fragile stdout parsing.
2. **Session discovery via process list**: Running `claude` processes are found via `ps`, then matched to their session data via `/proc/{pid}/cwd` → project directory → JSONL files. Path encoding: `/home/user/project` → `-home-user-project` in `~/.claude/projects/`.
3. **Agent status is derived**: No explicit agent status field exists in Claude Code. Status is inferred from task ownership (has in_progress task → running, only completed → completed, etc.).
4. **Session activity from debug log age**: `~/.claude/debug/{session}.txt` mtime determines if session is active (<30s), idle (<5min), or dead.
5. **In-process agents share PID**: `backendType: "in-process"` means agents run in the lead's Node.js process. Cannot use PID-based agent detection.
6. **No API keys**: SwarmDash never contacts Claude API. All data comes from local filesystem + process list.
