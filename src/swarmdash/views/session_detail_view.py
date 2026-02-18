"""Session detail view — shows full info for a single Claude Code session."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Static

from swarmdash.state import SwarmState


def _format_uptime(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    hours = seconds // 3600
    mins = (seconds % 3600) // 60
    if hours < 24:
        return f"{hours}h {mins}m"
    days = hours // 24
    return f"{days}d {hours % 24}h {mins}m"


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes}B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f}KB"
    return f"{size_bytes / (1024 * 1024):.1f}MB"


class SessionDetailView(VerticalScroll):
    """Displays detailed information about a single Claude Code session."""

    def __init__(self, state: SwarmState, session_id: str) -> None:
        super().__init__()
        self.state = state
        self.session_id = session_id

    def compose(self) -> ComposeResult:
        session = self.state.get_session_by_id(self.session_id)
        if not session:
            yield Static(f"[bold red]Session '{self.session_id}' not found[/]")
            return

        # Header
        status_color = {
            "active": "green",
            "idle": "yellow",
            "dead": "red",
        }.get(session.status.value, "white")

        yield Static(
            f"[bold]Session: {session.session_id[:12]}…[/]  "
            f"PID: [cyan]{session.pid}[/]  "
            f"Status: [{status_color}]{session.status.value}[/]"
        )
        yield Static("─" * 70)

        # Process info
        yield Static("[bold]Process[/]")
        yield Static(f"  CWD:       [cyan]{session.cwd}[/]")
        yield Static(f"  Started:   {session.started_at}")
        yield Static(f"  Uptime:    {_format_uptime(session.uptime_seconds)}")
        yield Static(f"  CPU:       {session.cpu_percent:.1f}%")
        yield Static(f"  Memory:    {session.memory_mb:.0f} MB")
        yield Static(f"  Debug Log: {_format_size(session.debug_log_size)}")
        yield Static(
            f"  Activity:  {_format_uptime(session.last_activity_seconds)} ago"
            if session.last_activity_seconds > 0
            else "  Activity:  just now"
        )
        yield Static("")

        # Team info
        if session.team_name:
            yield Static(f"[bold]Team: [green]{session.team_name}[/][/]")
            team = self.state.watcher.load_team(session.team_name)
            if team:
                yield Static(f"  Description: {team.description}")
                yield Static(f"  Agents: {team.agent_count}")
                for member in team.members:
                    yield Static(
                        f"    [{member.color or 'white'}]●[/] {member.name} "
                        f"({member.agent_type}) — {member.model}"
                    )
            yield Static("")

        # First prompt
        if session.first_prompt:
            yield Static("[bold]First Prompt[/]")
            yield Static("─" * 70)
            yield Static(f"  {session.first_prompt}")
            yield Static("")

        # Session files
        yield Static("[bold]Files[/]")
        yield Static("─" * 70)
        debug_path = f"~/.claude/debug/{session.session_id}.txt"
        yield Static(f"  Debug Log:  {debug_path}")
        if session.project_dir_name:
            proj = session.project_dir_name
            sid = session.session_id
            yield Static(f"  Session Log: ~/.claude/projects/-{proj}/{sid}.jsonl")

    def refresh_view(self) -> None:
        """Rebuild the detail view with fresh data."""
        self.remove_children()
        for widget in self.compose():
            self.mount(widget)
