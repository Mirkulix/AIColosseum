"""Sessions overview — lists all running Claude Code sessions on the system."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import DataTable, Static

from swarmdash.models import SessionStatus
from swarmdash.state import SwarmState

STATUS_ICONS = {
    SessionStatus.active: "[bold green]●[/]",
    SessionStatus.idle: "[bold yellow]○[/]",
    SessionStatus.dead: "[dim red]✗[/]",
}


def _format_uptime(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    hours = seconds // 3600
    mins = (seconds % 3600) // 60
    if hours < 24:
        return f"{hours}h {mins}m"
    days = hours // 24
    return f"{days}d {hours % 24}h"


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes}B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes // 1024}KB"
    return f"{size_bytes // (1024 * 1024)}MB"


class SessionsView(Vertical):
    """Displays all running Claude Code sessions."""

    BINDINGS = [
        Binding("enter", "select_session", "Open Detail"),
    ]

    class SessionSelected(Message):
        def __init__(self, session_id: str) -> None:
            self.session_id = session_id
            super().__init__()

    def __init__(self, state: SwarmState) -> None:
        super().__init__()
        self.state = state

    def compose(self) -> ComposeResult:
        yield Static("[bold]Claude Code Sessions[/]", id="sessions-header")
        yield DataTable(id="sessions-table")

    def on_mount(self) -> None:
        table = self.query_one("#sessions-table", DataTable)
        table.cursor_type = "row"
        table.add_columns(
            "",
            "PID",
            "Project",
            "Status",
            "Uptime",
            "CPU%",
            "Mem",
            "Team",
            "Prompt",
        )
        self.refresh_table()

    def refresh_table(self) -> None:
        table = self.query_one("#sessions-table", DataTable)
        table.clear()
        for session in self.state.sessions:
            icon = STATUS_ICONS.get(session.status, "?")
            # Extract short project name from cwd
            project = session.cwd.split("/")[-1] if session.cwd else "?"
            team = session.team_name or "—"
            fp = session.first_prompt
            prompt = (fp[:50] + "…") if len(fp) > 50 else (fp or "—")
            table.add_row(
                icon,
                str(session.pid),
                project,
                session.status.value,
                _format_uptime(session.uptime_seconds),
                f"{session.cpu_percent:.1f}",
                f"{session.memory_mb:.0f}MB",
                team,
                prompt,
                key=session.session_id,
            )

    def action_select_session(self) -> None:
        table = self.query_one("#sessions-table", DataTable)
        if table.cursor_row is not None and self.state.sessions:
            row_key, _ = table.coordinate_to_cell_key(table.cursor_coordinate)
            self.post_message(self.SessionSelected(str(row_key)))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self.post_message(self.SessionSelected(str(event.row_key.value)))
