"""Agent detail view — shows tasks, messages, and metadata for a selected agent."""

from __future__ import annotations

import json

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Static

from swarmdash.state import SwarmState


class DetailView(VerticalScroll):
    """Displays detailed information about a single agent."""

    def __init__(self, state: SwarmState, agent_name: str) -> None:
        super().__init__()
        self.state = state
        self.agent_name = agent_name

    def compose(self) -> ComposeResult:
        agent = self.state.team.get_agent(self.agent_name) if self.state.team else None
        if not agent:
            yield Static(f"[bold red]Agent '{self.agent_name}' not found[/]")
            return

        # Agent header
        yield Static(
            f"[bold]Agent: {agent.name}[/]  "
            f"[dim]{agent.agent_type}[/]  "
            f"Model: [cyan]{agent.model}[/]",
            id="detail-header",
        )
        yield Static(
            f"Status: [bold]{agent.status.value}[/] | "
            f"Color: {agent.color} | "
            f"CWD: [dim]{agent.cwd}[/]"
        )
        yield Static("")

        # Tasks section
        tasks = self.state.get_agent_tasks(self.agent_name)
        yield Static("[bold]Tasks[/]")
        yield Static("─" * 70)
        if tasks:
            for task in tasks:
                status_color = {
                    "pending": "yellow",
                    "in_progress": "green",
                    "completed": "blue",
                }.get(task.status.value, "white")
                blocked = ""
                if task.blocked_by:
                    ids = ", #".join(task.blocked_by)
                    blocked = f" [dim](blocked by #{ids})[/]"
                yield Static(
                    f"  #{task.id} [{status_color}][{task.status.value}][/] {task.subject}{blocked}"
                )
        else:
            yield Static("  [dim]No tasks assigned[/]")

        yield Static("")

        # Messages section
        messages = self.state.get_agent_messages(self.agent_name)
        yield Static("[bold]Messages[/]")
        yield Static("─" * 70)
        if messages:
            for msg in messages[-20:]:  # Show last 20 messages
                read_marker = "" if msg.read else " [bold yellow]●[/]"
                # Try to parse structured message
                try:
                    parsed = json.loads(msg.text)
                    msg_type = parsed.get("type", "message")
                    subject = parsed.get("subject", parsed.get("content", msg.text[:80]))
                    yield Static(
                        f"  {msg.timestamp[:8]} [{msg.color}]{msg.from_agent}[/] "
                        f"[dim]{msg_type}:[/] {subject}{read_marker}"
                    )
                except (json.JSONDecodeError, AttributeError):
                    yield Static(
                        f"  {msg.timestamp[:8]} [{msg.color}]{msg.from_agent}[/] "
                        f"{msg.text[:100]}{read_marker}"
                    )
        else:
            yield Static("  [dim]No messages[/]")

    def refresh_view(self) -> None:
        """Rebuild the detail view with fresh data."""
        self.remove_children()
        for widget in self.compose():
            self.mount(widget)
