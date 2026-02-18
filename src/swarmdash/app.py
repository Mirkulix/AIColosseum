"""Main Textual application for SwarmDash."""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.css.query import NoMatches
from textual.widgets import Footer, Header, Static

from swarmdash.state import SwarmState
from swarmdash.views.detail_view import DetailView
from swarmdash.views.session_detail_view import SessionDetailView
from swarmdash.views.sessions_view import SessionsView
from swarmdash.views.status_bar import SwarmStatusBar
from swarmdash.views.swarm_view import SwarmView
from swarmdash.watcher import SwarmWatcher

CSS = """
Screen {
    layout: vertical;
}

#swarm-header, #sessions-header {
    height: 1;
    background: $primary-background;
    color: $text;
    text-style: bold;
    padding: 0 1;
}

#agent-table, #sessions-table {
    height: 1fr;
}

#main-content {
    height: 1fr;
}

#tab-bar {
    dock: top;
    height: 1;
    background: $surface;
    padding: 0 1;
}

#status-bar {
    dock: bottom;
    height: 1;
    background: $accent;
    color: $text;
    padding: 0 1;
}

#no-team {
    height: 1fr;
    content-align: center middle;
    text-align: center;
}

DetailView, SessionDetailView {
    height: 1fr;
    padding: 1 2;
}
"""


class SwarmDashApp(App):
    """Terminal dashboard for Claude Code Agent Swarms."""

    TITLE = "SwarmDash"
    SUB_TITLE = "Claude Code Agent Dashboard"
    CSS = CSS

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("escape", "go_back", "Back"),
        Binding("r", "refresh", "Refresh"),
        Binding("1", "show_sessions", "Sessions"),
        Binding("2", "show_swarm", "Swarm"),
    ]

    def __init__(self, team_name: str | None = None, claude_dir: Path | None = None):
        super().__init__()
        watcher = SwarmWatcher(claude_dir or Path.home() / ".claude")
        self.state = SwarmState(watcher, team_name)
        # Views: "sessions", "swarm", "agent_detail", "session_detail"
        self._current_view = "sessions"
        self._selected_agent: str | None = None
        self._selected_session: str | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(self._render_tab_bar(), id="tab-bar")
        yield Vertical(id="main-content")
        yield SwarmStatusBar(self.state, id="status-bar")
        yield Footer()

    def _render_tab_bar(self) -> str:
        is_sessions = self._current_view in ("sessions", "session_detail")
        sessions_style = "bold reverse" if is_sessions else "dim"
        is_swarm = self._current_view in ("swarm", "agent_detail")
        swarm_style = "bold reverse" if is_swarm else "dim"
        return f" [{sessions_style}] 1 Sessions [/]  [{swarm_style}] 2 Swarm [/]"

    def _update_tab_bar(self) -> None:
        try:
            tab_bar = self.query_one("#tab-bar", Static)
            tab_bar.update(self._render_tab_bar())
        except NoMatches:
            pass

    def on_mount(self) -> None:
        self.state.refresh()
        self._show_sessions_view()
        self.set_interval(2.0, self._periodic_refresh)
        self.state.watcher.on_change(self._on_file_change)

    # --- View switching ---

    def _show_sessions_view(self) -> None:
        """Switch to the sessions overview."""
        self._current_view = "sessions"
        self._update_tab_bar()
        container = self.query_one("#main-content")
        container.remove_children()

        if not self.state.sessions:
            container.mount(
                Static(
                    "[bold yellow]No running Claude Code sessions found.[/]\n\n"
                    "Start Claude Code in a terminal and SwarmDash will detect it.\n\n"
                    "[dim]Press 'r' to refresh[/]",
                    id="no-team",
                )
            )
        else:
            container.mount(SessionsView(self.state))

    def _show_session_detail(self, session_id: str) -> None:
        """Switch to session detail view."""
        self._current_view = "session_detail"
        self._selected_session = session_id
        self._update_tab_bar()
        container = self.query_one("#main-content")
        container.remove_children()
        container.mount(SessionDetailView(self.state, session_id))

    def _show_swarm_view(self) -> None:
        """Switch to the swarm overview."""
        self._current_view = "swarm"
        self._update_tab_bar()
        container = self.query_one("#main-content")
        container.remove_children()

        if not self.state.team:
            container.mount(
                Static(
                    "[bold yellow]No active team found.[/]\n\n"
                    "Start a Claude Code swarm and SwarmDash will detect it.\n"
                    "Watching: ~/.claude/teams/\n\n"
                    "[dim]Press 'r' to refresh | Press '1' for Sessions[/]",
                    id="no-team",
                )
            )
        else:
            container.mount(SwarmView(self.state))

    def _show_agent_detail(self, agent_name: str) -> None:
        """Switch to agent detail view."""
        self._current_view = "agent_detail"
        self._selected_agent = agent_name
        self._update_tab_bar()
        container = self.query_one("#main-content")
        container.remove_children()
        container.mount(DetailView(self.state, agent_name))

    # --- Event handlers ---

    def on_swarm_view_agent_selected(self, event: SwarmView.AgentSelected) -> None:
        self._show_agent_detail(event.agent_name)

    def on_sessions_view_session_selected(self, event: SessionsView.SessionSelected) -> None:
        self._show_session_detail(event.session_id)

    def action_show_sessions(self) -> None:
        self._show_sessions_view()

    def action_show_swarm(self) -> None:
        self._show_swarm_view()

    def action_go_back(self) -> None:
        if self._current_view == "agent_detail":
            self._show_swarm_view()
        elif self._current_view == "session_detail":
            self._show_sessions_view()

    def action_refresh(self) -> None:
        self.state.refresh()
        self._rebuild_current_view()

    def _periodic_refresh(self) -> None:
        """Refresh state from disk periodically."""
        self.state.refresh()
        self._rebuild_current_view()

    def _rebuild_current_view(self) -> None:
        if self._current_view == "sessions":
            try:
                sessions_view = self.query_one(SessionsView)
                sessions_view.refresh_table()
            except NoMatches:
                self._show_sessions_view()
        elif self._current_view == "swarm":
            try:
                swarm_view = self.query_one(SwarmView)
                swarm_view.refresh_table()
            except NoMatches:
                self._show_swarm_view()
        elif self._current_view == "agent_detail" and self._selected_agent:
            try:
                detail_view = self.query_one(DetailView)
                detail_view.refresh_view()
            except NoMatches:
                self._show_agent_detail(self._selected_agent)
        elif self._current_view == "session_detail" and self._selected_session:
            try:
                detail_view = self.query_one(SessionDetailView)
                detail_view.refresh_view()
            except NoMatches:
                self._show_session_detail(self._selected_session)

        try:
            status_bar = self.query_one("#status-bar", SwarmStatusBar)
            status_bar.refresh()
        except NoMatches:
            pass

    def _on_file_change(self, event_type: str, data: dict) -> None:
        """Handle file change events from the watcher."""
        self.call_from_thread(self.action_refresh)
