# SwarmDash

Terminal Dashboard for Claude Code Agent Swarms.

Watches `~/.claude/teams/` and `~/.claude/tasks/` directories to visualize agent activity in real-time — completely in the terminal and without API keys.

## Install

```bash
uv sync
```

## Usage

```bash
# Watch a specific team
swarmdash watch my-team

# Auto-discover and watch the first active team
swarmdash watch

# List all active teams
swarmdash list-teams
```

## How it works

SwarmDash observes the structured JSON files that Claude Code creates when running agent teams:

- `~/.claude/teams/{name}/config.json` — Team members and metadata
- `~/.claude/tasks/{name}/{id}.json` — Tasks with status and ownership
- `~/.claude/teams/{name}/inboxes/{agent}.json` — Agent messages

No stdout parsing, no API calls, no key configuration needed.
