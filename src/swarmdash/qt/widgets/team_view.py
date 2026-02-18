"""Composite team view: agent cards + task board + agent detail."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Task, Team
from swarmdash.qt.widgets.agent_detail import AgentDetailPanel
from swarmdash.qt.widgets.task_board import TaskBoard
from swarmdash.qt.widgets.team_panel import TeamPanel


class TeamView(QWidget):
    """Full team view: team selector, agent cards, task board, and agent detail."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("teamView")

        self._team: Team | None = None
        self._tasks: list[Task] = []
        self._get_agent_tasks = None  # callback
        self._get_agent_messages = None  # callback

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Top bar: team selector
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(12, 8, 12, 8)
        top_bar.setSpacing(8)

        team_label = QLabel("Team:")
        team_font = QFont()
        team_font.setPointSize(11)
        team_font.setBold(True)
        team_label.setFont(team_font)
        top_bar.addWidget(team_label)

        self._team_combo = QComboBox()
        self._team_combo.setMinimumWidth(200)
        self._team_combo.setPlaceholderText("Select a team...")
        self._team_combo.currentTextChanged.connect(self._on_team_selected)
        top_bar.addWidget(self._team_combo)

        top_bar.addStretch()

        self._team_info = QLabel()
        info_font = QFont()
        info_font.setPointSize(10)
        self._team_info.setFont(info_font)
        self._team_info.setStyleSheet("color: #9395b0;")
        top_bar.addWidget(self._team_info)

        layout.addLayout(top_bar)

        # Stacked widget: main view vs agent detail
        self._stack = QStackedWidget()

        # Page 0: main layout (agents + tasks side by side)
        main_page = QWidget()
        main_layout = QVBoxLayout(main_page)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("teamSplitter")

        # Left: agent cards
        self._team_panel = TeamPanel()
        self._team_panel.agent_selected.connect(self._show_agent_detail)
        splitter.addWidget(self._team_panel)

        # Right: task board
        self._task_board = TaskBoard()
        splitter.addWidget(self._task_board)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)

        main_layout.addWidget(splitter)
        self._stack.addWidget(main_page)

        # Page 1: agent detail
        self._agent_detail = AgentDetailPanel()
        self._agent_detail.back_requested.connect(self._show_main)
        self._stack.addWidget(self._agent_detail)

        layout.addWidget(self._stack)

        # Placeholder for no-team state
        ph_text = "No active teams found\nStart a Claude Code swarm to see teams here"
        self._placeholder = QLabel(ph_text)
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_font = QFont()
        ph_font.setPointSize(13)
        self._placeholder.setFont(ph_font)
        self._placeholder.setStyleSheet("color: #666680;")
        self._placeholder.setVisible(False)
        layout.addWidget(self._placeholder)

        # Signal to notify parent of team selection
        self._team_change_callback = None

    def set_callbacks(
        self,
        get_agent_tasks,
        get_agent_messages,
        on_team_change=None,
        on_create_task=None,
    ) -> None:
        """Set callback functions for fetching agent data."""
        self._get_agent_tasks = get_agent_tasks
        self._get_agent_messages = get_agent_messages
        self._team_change_callback = on_team_change
        self._create_task_callback = on_create_task

        if on_create_task:
            self._task_board.task_create_requested.connect(
                lambda subj, desc: self._on_create_task(subj, desc)
            )

    def update_team_list(self, teams: list[str]) -> None:
        """Update the team selector combo box."""
        current = self._team_combo.currentText()
        self._team_combo.blockSignals(True)
        self._team_combo.clear()
        for name in sorted(teams):
            self._team_combo.addItem(name)
        # Restore selection
        if current and current in teams:
            self._team_combo.setCurrentText(current)
        elif teams:
            self._team_combo.setCurrentIndex(0)
        self._team_combo.blockSignals(False)

    def set_team(self, team: Team | None, tasks: list[Task]) -> None:
        """Update the displayed team and tasks."""
        self._team = team
        self._tasks = tasks

        has_team = team is not None
        self._stack.setVisible(has_team)
        self._placeholder.setVisible(not has_team)

        if team:
            self._team_panel.set_team(team, tasks)
            self._task_board.set_tasks(tasks)

            # Build agent color map for task board
            color_map = {}
            for agent in team.members:
                if agent.color:
                    color_map[agent.name] = agent.color
            self._task_board.set_agent_colors(color_map)

            # Update info label
            running = sum(1 for a in team.members if a.status.value == "running")
            self._team_info.setText(
                f"{team.agent_count} agents \u00b7 {running} running \u00b7 {len(tasks)} tasks"
            )

    def _on_create_task(self, subject: str, description: str) -> None:
        """Forward task creation to the callback with the current team name."""
        team_name = self._team_combo.currentText()
        if team_name and self._create_task_callback:
            self._create_task_callback(team_name, subject, description)

    def _on_team_selected(self, team_name: str) -> None:
        if team_name and self._team_change_callback:
            self._team_change_callback(team_name)

    def _show_agent_detail(self, agent_name: str) -> None:
        """Switch to agent detail view."""
        if not self._team:
            return
        agent = self._team.get_agent(agent_name)
        if not agent:
            return

        tasks = self._get_agent_tasks(agent_name) if self._get_agent_tasks else []
        messages = self._get_agent_messages(agent_name) if self._get_agent_messages else []

        self._agent_detail.set_agent(agent, tasks, messages)
        self._stack.setCurrentIndex(1)

    def _show_main(self) -> None:
        """Switch back to the main team/tasks view."""
        self._stack.setCurrentIndex(0)
