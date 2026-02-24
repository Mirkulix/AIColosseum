"""Team panel showing agents as visual cards."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Agent, AgentStatus, InboxMessage, Task, Team

AGENT_COLORS: dict[str, str] = {
    "blue": "#60a5fa",
    "green": "#4ade80",
    "red": "#f87171",
    "yellow": "#facc15",
    "purple": "#a78bfa",
}
DEFAULT_COLOR = "#94a3b8"

STATUS_COLORS: dict[AgentStatus, str] = {
    AgentStatus.running: "#4ade80",
    AgentStatus.idle: "#94a3b8",
    AgentStatus.completed: "#60a5fa",
    AgentStatus.unknown: "#94a3b8",
}

STATUS_LABELS: dict[AgentStatus, str] = {
    AgentStatus.running: "Running",
    AgentStatus.idle: "Idle",
    AgentStatus.completed: "Completed",
    AgentStatus.unknown: "Unknown",
}


def _resolve_color(name: str) -> str:
    """Map an agent color name to a hex value."""
    return AGENT_COLORS.get(name.lower(), DEFAULT_COLOR)


class AgentCard(QWidget):
    """A card representing a single agent."""

    clicked = Signal()

    def __init__(self, agent: Agent, tasks: list[Task], parent: QWidget | None = None):
        super().__init__(parent)
        self._agent = agent
        self.setObjectName("agentCard")
        self.setProperty("class", "card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        hex_color = _resolve_color(agent.color)

        # --- Layout ---
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Color strip on left edge
        strip = QWidget()
        strip.setFixedWidth(4)
        strip.setStyleSheet(f"background: {hex_color}; border-radius: 2px;")
        outer.addWidget(strip)

        # Content area
        content = QVBoxLayout()
        content.setContentsMargins(16, 16, 16, 16)
        content.setSpacing(4)

        # Row 1: name + status badge
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        name_label = QLabel(agent.name)
        name_font = QFont()
        name_font.setPointSize(14)
        name_font.setBold(True)
        name_label.setFont(name_font)
        name_label.setObjectName("agentName")
        top_row.addWidget(name_label)

        top_row.addStretch()

        # Unread message badge (hidden by default)
        self._unread_badge = QLabel("0")
        self._unread_badge.setObjectName("unread-badge")
        self._unread_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._unread_badge.setVisible(False)
        top_row.addWidget(self._unread_badge)

        # Status badge (colored pill)
        status_color = STATUS_COLORS.get(agent.status, DEFAULT_COLOR)
        status_text = STATUS_LABELS.get(agent.status, "Unknown")
        badge = QLabel(status_text)
        badge.setObjectName("statusBadge")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_font = QFont()
        badge_font.setPointSize(9)
        badge.setFont(badge_font)
        badge.setStyleSheet(
            f"background: {status_color}; color: #1e1e2e; border-radius: 8px; padding: 2px 10px;"
        )
        top_row.addWidget(badge)

        content.addLayout(top_row)

        # Row 2: type + model (dimmed)
        meta_parts = []
        if agent.agent_type:
            meta_parts.append(agent.agent_type)
        if agent.model:
            meta_parts.append(agent.model)
        if meta_parts:
            meta_label = QLabel(" \u00b7 ".join(meta_parts))
            meta_font = QFont()
            meta_font.setPointSize(10)
            meta_label.setFont(meta_font)
            meta_label.setObjectName("agentMeta")
            meta_label.setStyleSheet("color: #a0a0b0;")
            content.addWidget(meta_label)

        # Row 3: current task (if any)
        if agent.current_task:
            task_label = QLabel(agent.current_task)
            task_font = QFont()
            task_font.setPointSize(10)
            task_font.setItalic(True)
            task_label.setFont(task_font)
            task_label.setObjectName("agentTask")
            task_label.setStyleSheet("color: #c0c0d0;")
            task_label.setWordWrap(True)
            content.addWidget(task_label)

        outer.addLayout(content, 1)

    def set_unread_count(self, count: int) -> None:
        """Show or hide the unread badge with the given count."""
        if count > 0:
            self._unread_badge.setText(str(count))
            self._unread_badge.setVisible(True)
        else:
            self._unread_badge.setVisible(False)

    @property
    def agent(self) -> Agent:
        return self._agent

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class TeamPanel(QWidget):
    """Shows agents as visual cards in a scrollable list."""

    agent_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("teamPanel")

        self._cards: list[AgentCard] = []
        self._cards_by_name: dict[str, AgentCard] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Scroll area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setObjectName("teamScroll")

        # Inner container
        self._container = QWidget()
        self._container.setObjectName("teamContainer")
        self._inner_layout = QVBoxLayout(self._container)
        self._inner_layout.setContentsMargins(12, 12, 12, 12)
        self._inner_layout.setSpacing(8)

        # Placeholder
        self._placeholder = QLabel("No team selected")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder_font = QFont()
        placeholder_font.setPointSize(13)
        self._placeholder.setFont(placeholder_font)
        self._placeholder.setStyleSheet("color: #666680;")
        self._inner_layout.addWidget(self._placeholder)
        self._inner_layout.addStretch()

        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll)

    def set_team(
        self,
        team: Team,
        tasks: list[Task],
        messages: dict[str, list[InboxMessage]] | None = None,
    ) -> None:
        """Populate the panel with agent cards for the given team."""
        # Clear existing cards
        self._clear()

        if not team.members:
            self._placeholder.setText("No agents in team")
            self._placeholder.setVisible(True)
            self._inner_layout.addStretch()
            return

        self._placeholder.setVisible(False)

        for agent in team.members:
            agent_tasks = [t for t in tasks if t.owner == agent.name]
            card = AgentCard(agent, agent_tasks)
            card.clicked.connect(lambda name=agent.name: self.agent_selected.emit(name))
            self._cards.append(card)
            self._cards_by_name[agent.name] = card
            self._inner_layout.addWidget(card)

            # Set unread badge count if messages provided
            if messages and agent.name in messages:
                unread = sum(1 for m in messages[agent.name] if not m.read)
                card.set_unread_count(unread)

        self._inner_layout.addStretch()

    def _clear(self) -> None:
        """Remove all cards and stretch items from the layout."""
        for card in self._cards:
            self._inner_layout.removeWidget(card)
            card.deleteLater()
        self._cards.clear()
        self._cards_by_name.clear()

        # Remove stretch items
        while self._inner_layout.count() > 1:
            item = self._inner_layout.takeAt(self._inner_layout.count() - 1)
            if item.widget() and item.widget() is not self._placeholder:
                item.widget().deleteLater()
