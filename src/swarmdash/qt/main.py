"""Entry point for SwarmDash Qt GUI."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication

from swarmdash.qt.data_bridge import SwarmDataBridge
from swarmdash.qt.main_window import SwarmDashWindow
from swarmdash.qt.theme import DARK_THEME_QSS
from swarmdash.qt.widgets.activity_panel import ActivityPanel
from swarmdash.qt.widgets.sessions_panel import SessionsPanel
from swarmdash.qt.widgets.team_view import TeamView


def run_gui(
    team_name: str | None = None,
    claude_dir: Path | None = None,
) -> None:
    """Launch the SwarmDash Qt GUI.

    Args:
        team_name: Optional team name to filter the initial view.
        claude_dir: Optional custom ~/.claude directory path.
    """
    app = QApplication(sys.argv)
    app.setApplicationName("SwarmDash")
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_THEME_QSS)

    # --- Data bridge ---
    bridge = SwarmDataBridge(claude_dir=claude_dir, team_name=team_name)

    # --- Main window ---
    window = SwarmDashWindow()

    # --- Sessions panel ---
    sessions_panel = SessionsPanel()
    window.add_panel(sessions_panel, "\u26a1", "Sessions")

    # --- Team view (agents + tasks) ---
    team_view = TeamView()
    team_view.set_callbacks(
        get_agent_tasks=bridge.get_agent_tasks,
        get_agent_messages=bridge.get_agent_messages,
        on_team_change=bridge.set_team,
        on_create_task=bridge.create_task,
        on_send_message=bridge.send_message_to_agent,
        get_messages=bridge.get_all_agent_messages,
        on_update_task=bridge.update_task,
        on_delete_task=bridge.delete_task,
    )
    window.add_panel(team_view, "\u25c6", "Teams")

    # --- Activity panel ---
    activity_panel = ActivityPanel()
    activity_panel.set_find_jsonl_callback(bridge.find_session_jsonl)
    window.add_panel(activity_panel, "\u25b6", "Activity")

    # --- Connect signals ---
    bridge.sessions_updated.connect(sessions_panel.set_sessions)
    bridge.sessions_updated.connect(activity_panel.set_sessions)
    bridge.team_updated.connect(team_view.set_team)
    bridge.teams_discovered.connect(team_view.update_team_list)
    bridge.status_updated.connect(
        lambda s: window.update_status(
            session_count=s.get("sessions", 0),
            active_count=s.get("active_sessions", 0),
            team_count=s.get("agents", 0),
        )
    )

    # --- Prompt control wiring ---
    detail = sessions_panel.detail_panel
    detail.prompt_requested.connect(bridge.send_prompt)
    bridge.prompt_output.connect(
        lambda sid, line: detail.append_prompt_output(line)
        if detail._session and detail._session.session_id == sid
        else None
    )
    bridge.prompt_completed.connect(
        lambda sid, rc: detail.set_prompt_completed(rc)
        if detail._session and detail._session.session_id == sid
        else None
    )
    bridge.prompt_error.connect(
        lambda sid, msg: detail.set_prompt_error(msg)
        if detail._session and detail._session.session_id == sid
        else None
    )

    # --- "Open Team View" button wiring ---
    detail.team_view_requested.connect(
        lambda name: (bridge.set_team(name), window.set_view(1))
    )

    # --- Refresh wiring ---
    window.refresh_requested.connect(bridge.force_refresh)
    bridge.refreshed.connect(window.reset_refresh_countdown)

    # --- Keyboard shortcuts ---
    escape_shortcut = QShortcut(QKeySequence("Escape"), window)
    escape_shortcut.activated.connect(team_view._show_main)

    # --- Cleanup on exit ---
    def _cleanup():
        bridge.stop()
        activity_panel.cleanup()

    app.aboutToQuit.connect(_cleanup)

    # --- Start ---
    bridge.start()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_gui()
