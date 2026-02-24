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

from swarmdash.models import InboxMessage, Task, Team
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
        self._send_message_callback = None  # callback
        self._get_messages_callback = None  # callback
        self._update_task_callback = None  # callback
        self._delete_task_callback = None  # callback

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

        # Team metadata section (collapsible)
        self._team_meta_widget = QWidget()
        self._team_meta_widget.setObjectName("teamMetaSection")
        meta_layout = QVBoxLayout(self._team_meta_widget)
        meta_layout.setContentsMargins(12, 0, 12, 8)
        meta_layout.setSpacing(2)

        self._team_description = QLabel()
        desc_font = QFont()
        desc_font.setPointSize(10)
        self._team_description.setFont(desc_font)
        self._team_description.setWordWrap(True)
        self._team_description.setStyleSheet("color: #c0c0d0;")
        meta_layout.addWidget(self._team_description)

        self._team_lead_label = QLabel()
        lead_font = QFont()
        lead_font.setPointSize(10)
        self._team_lead_label.setFont(lead_font)
        self._team_lead_label.setStyleSheet("color: #9395b0;")
        meta_layout.addWidget(self._team_lead_label)

        self._team_created_label = QLabel()
        created_font = QFont()
        created_font.setPointSize(10)
        self._team_created_label.setFont(created_font)
        self._team_created_label.setStyleSheet("color: #9395b0;")
        meta_layout.addWidget(self._team_created_label)

        self._team_meta_widget.setVisible(False)
        layout.addWidget(self._team_meta_widget)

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
        on_send_message=None,
        get_messages=None,
        on_update_task=None,
        on_delete_task=None,
    ) -> None:
        """Set callback functions for fetching agent data."""
        self._get_agent_tasks = get_agent_tasks
        self._get_agent_messages = get_agent_messages
        self._team_change_callback = on_team_change
        self._create_task_callback = on_create_task
        self._send_message_callback = on_send_message
        self._get_messages_callback = get_messages
        self._update_task_callback = on_update_task
        self._delete_task_callback = on_delete_task

        if on_create_task:
            self._task_board.task_create_requested.connect(
                lambda subj, desc, owner: self._on_create_task(subj, desc, owner)
            )

        # Connect agent detail message sending
        self._agent_detail.message_send_requested.connect(self._on_send_message)

        # Connect task board management signals if they exist (added by Stream 2)
        if hasattr(self._task_board, "task_status_change_requested"):
            self._task_board.task_status_change_requested.connect(self._on_update_task_status)
        if hasattr(self._task_board, "task_assign_requested"):
            self._task_board.task_assign_requested.connect(self._on_assign_task)
        if hasattr(self._task_board, "task_delete_requested"):
            self._task_board.task_delete_requested.connect(self._on_delete_task)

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
        self._team_meta_widget.setVisible(False)

        if team:
            # Fetch messages for unread badges
            messages: dict[str, list[InboxMessage]] | None = None
            if self._get_messages_callback:
                try:
                    messages = self._get_messages_callback(team.name)
                except Exception:
                    messages = None

            self._team_panel.set_team(team, tasks, messages)
            self._task_board.set_tasks(tasks)

            # Provide available agent names to task board (for Stream 2 assignment)
            if hasattr(self._task_board, "set_available_agents"):
                agent_names = [a.name for a in team.members]
                self._task_board.set_available_agents(agent_names)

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

            # Update team metadata section
            self._update_team_metadata(team)

    def _on_create_task(self, subject: str, description: str, owner: str = "") -> None:
        """Forward task creation to the callback with the current team name."""
        team_name = self._team_combo.currentText()
        if team_name and self._create_task_callback:
            self._create_task_callback(team_name, subject, description, owner)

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

    def _on_send_message(self, agent_name: str, text: str) -> None:
        """Forward message send to the callback with the current team name."""
        team_name = self._team_combo.currentText()
        if team_name and self._send_message_callback:
            self._send_message_callback(team_name, agent_name, text)

    def _on_update_task_status(self, task_id: str, new_status: str) -> None:
        """Forward task status change to the callback."""
        team_name = self._team_combo.currentText()
        if team_name and self._update_task_callback:
            self._update_task_callback(team_name, task_id, status=new_status)

    def _on_assign_task(self, task_id: str, owner: str) -> None:
        """Forward task assignment to the callback."""
        team_name = self._team_combo.currentText()
        if team_name and self._update_task_callback:
            self._update_task_callback(team_name, task_id, owner=owner)

    def _on_delete_task(self, task_id: str) -> None:
        """Forward task deletion to the callback."""
        team_name = self._team_combo.currentText()
        if team_name and self._delete_task_callback:
            self._delete_task_callback(team_name, task_id)

    def _update_team_metadata(self, team: Team) -> None:
        """Update the collapsible team metadata section."""
        has_meta = bool(team.description or team.created_at)
        self._team_meta_widget.setVisible(has_meta)

        if team.description:
            self._team_description.setText(team.description)
            self._team_description.setVisible(True)
        else:
            self._team_description.setVisible(False)

        # Find lead agent name
        if team.lead_agent_id:
            lead_name = None
            for member in team.members:
                if member.agent_id == team.lead_agent_id:
                    lead_name = member.name
                    break
            if lead_name:
                self._team_lead_label.setText(f"Lead: {lead_name}")
                self._team_lead_label.setVisible(True)
            else:
                self._team_lead_label.setVisible(False)
        else:
            self._team_lead_label.setVisible(False)

        if team.created_at:
            from datetime import datetime, timezone

            try:
                dt = datetime.fromtimestamp(team.created_at / 1000, tz=timezone.utc)
                self._team_created_label.setText(f"Created: {dt.strftime('%Y-%m-%d %H:%M UTC')}")
                self._team_created_label.setVisible(True)
            except (OSError, ValueError):
                self._team_created_label.setVisible(False)
        else:
            self._team_created_label.setVisible(False)

    def _show_main(self) -> None:
        """Switch back to the main team/tasks view."""
        self._stack.setCurrentIndex(0)
