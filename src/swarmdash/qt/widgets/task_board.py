"""Kanban-style task board with Pending / In Progress / Completed columns."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Task, TaskStatus
from swarmdash.qt.widgets.task_create_dialog import TaskCreateDialog

# Column header colors
COLUMN_COLORS: dict[TaskStatus, str] = {
    TaskStatus.pending: "#facc15",
    TaskStatus.in_progress: "#4ade80",
    TaskStatus.completed: "#60a5fa",
}

COLUMN_TITLES: dict[TaskStatus, str] = {
    TaskStatus.pending: "Pending",
    TaskStatus.in_progress: "In Progress",
    TaskStatus.completed: "Completed",
}

# Agent color map (shared with team_panel)
AGENT_COLORS: dict[str, str] = {
    "blue": "#60a5fa",
    "green": "#4ade80",
    "red": "#f87171",
    "yellow": "#facc15",
    "purple": "#a78bfa",
}
DEFAULT_COLOR = "#94a3b8"

# Status labels for context menu
_STATUS_LABELS: dict[str, str] = {
    "pending": "Pending",
    "in_progress": "In Progress",
    "completed": "Completed",
}


class TaskCard(QWidget):
    """A card representing a single task in the kanban board."""

    context_status_change = Signal(str, str)  # task_id, new_status
    context_assign = Signal(str, str)  # task_id, agent_name (empty for unassign)
    context_delete = Signal(str)  # task_id

    def __init__(self, task: Task, parent: QWidget | None = None):
        super().__init__(parent)
        self._task_id = task.id
        self._available_agents: list[str] = []

        self.setObjectName("taskCard")
        self.setProperty("class", "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(4)

        # Top row: subject + task ID
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        subject = QLabel(task.subject)
        subject_font = QFont()
        subject_font.setBold(True)
        subject_font.setPointSize(11)
        subject.setFont(subject_font)
        subject.setWordWrap(True)
        subject.setObjectName("taskSubject")
        top_row.addWidget(subject, 1)

        task_id_label = QLabel(f"#{task.id}")
        id_font = QFont()
        id_font.setPointSize(9)
        task_id_label.setFont(id_font)
        task_id_label.setObjectName("taskId")
        task_id_label.setStyleSheet("color: #808098;")
        task_id_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        top_row.addWidget(task_id_label)

        layout.addLayout(top_row)

        # Owner row (with colored dot)
        if task.owner:
            owner_row = QHBoxLayout()
            owner_row.setSpacing(6)

            # Colored dot
            dot = QLabel("\u25cf")
            dot_font = QFont()
            dot_font.setPointSize(8)
            dot.setFont(dot_font)
            dot.setStyleSheet(f"color: {DEFAULT_COLOR};")
            dot.setFixedWidth(14)
            owner_row.addWidget(dot)

            owner_label = QLabel(task.owner)
            owner_font = QFont()
            owner_font.setPointSize(10)
            owner_label.setFont(owner_font)
            owner_label.setObjectName("taskOwner")
            owner_label.setStyleSheet("color: #a0a0b0;")
            owner_row.addWidget(owner_label)
            owner_row.addStretch()

            layout.addLayout(owner_row)

        # Blocked indicator
        if task.blocked_by:
            blocked_ids = ", ".join(f"#{bid}" for bid in task.blocked_by)
            blocked_label = QLabel(f"Blocked by {blocked_ids}")
            blocked_font = QFont()
            blocked_font.setPointSize(9)
            blocked_font.setItalic(True)
            blocked_label.setFont(blocked_font)
            blocked_label.setObjectName("taskBlocked")
            blocked_label.setStyleSheet("color: #f87171;")
            layout.addWidget(blocked_label)

        # Build rich tooltip
        self._build_tooltip(task)

    @property
    def task_id(self) -> str:
        return self._task_id

    def set_available_agents(self, agents: list[str]) -> None:
        """Store agent list for context menu population."""
        self._available_agents = list(agents)

    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)

        # Set Status submenu
        status_menu = menu.addMenu("Set Status")
        for status_value, label in _STATUS_LABELS.items():
            action = QAction(label, self)
            action.setData(status_value)
            action.triggered.connect(
                lambda checked, s=status_value: self.context_status_change.emit(self._task_id, s)
            )
            status_menu.addAction(action)

        # Assign To submenu
        assign_menu = menu.addMenu("Assign To...")
        unassign_action = QAction("(Unassign)", self)
        unassign_action.triggered.connect(lambda: self.context_assign.emit(self._task_id, ""))
        assign_menu.addAction(unassign_action)
        if self._available_agents:
            assign_menu.addSeparator()
            for agent in self._available_agents:
                agent_action = QAction(agent, self)
                agent_action.triggered.connect(
                    lambda checked, a=agent: self.context_assign.emit(self._task_id, a)
                )
                assign_menu.addAction(agent_action)

        menu.addSeparator()

        # Delete
        delete_action = QAction("Delete", self)
        delete_action.triggered.connect(lambda: self.context_delete.emit(self._task_id))
        menu.addAction(delete_action)

        menu.exec(self.mapToGlobal(pos))

    def _build_tooltip(self, task: Task) -> None:
        """Build an HTML tooltip showing task details."""
        from html import escape

        parts: list[str] = [
            '<div style="padding: 4px; max-width: 350px;">'
            f'<b style="font-size: 11pt;">#{escape(task.id)} - {escape(task.subject)}</b>'
        ]

        if task.description:
            desc = escape(task.description)
            # Truncate long descriptions
            if len(desc) > 300:
                desc = desc[:300] + "..."
            parts.append(f'<p style="color: #c0c0d0; margin: 4px 0;">{desc}</p>')

        rows: list[str] = []
        if task.owner:
            rows.append(f"<tr><td><b>Owner:</b></td><td>{escape(task.owner)}</td></tr>")
        if task.active_form:
            rows.append(f"<tr><td><b>Activity:</b></td><td>{escape(task.active_form)}</td></tr>")
        if task.blocked_by:
            blocked = ", ".join(f"#{escape(bid)}" for bid in task.blocked_by)
            rows.append(
                f'<tr><td><b>Blocked by:</b></td><td style="color: #f87171;">{blocked}</td></tr>'
            )
        if task.blocks:
            blocks = ", ".join(f"#{escape(bid)}" for bid in task.blocks)
            rows.append(f"<tr><td><b>Blocks:</b></td><td>{blocks}</td></tr>")

        if rows:
            parts.append(
                '<table style="margin-top: 4px;" cellpadding="2">' + "".join(rows) + "</table>"
            )

        parts.append("</div>")
        self.setToolTip("".join(parts))

    def set_owner_color(self, color_name: str) -> None:
        """Update the owner dot color after construction."""
        hex_color = AGENT_COLORS.get(color_name.lower(), DEFAULT_COLOR)
        # Find the dot label (the unicode circle)
        for child in self.findChildren(QLabel):
            if child.text() == "\u25cf":
                child.setStyleSheet(f"color: {hex_color};")
                break


class _Column(QWidget):
    """A single kanban column with a header and scrollable card list."""

    # Propagated signals from TaskCards
    card_status_change = Signal(str, str)  # task_id, new_status
    card_assign = Signal(str, str)  # task_id, agent_name
    card_delete = Signal(str)  # task_id

    def __init__(self, status: TaskStatus, parent: QWidget | None = None):
        super().__init__(parent)
        self._status = status
        self._available_agents: list[str] = []
        self.setObjectName(f"column_{status.value}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Header: title + count badge
        header = QHBoxLayout()
        header.setSpacing(8)
        header.setContentsMargins(4, 0, 4, 0)

        color = COLUMN_COLORS[status]
        title = COLUMN_TITLES[status]

        # Color indicator + title
        indicator = QLabel("\u25cf")
        indicator_font = QFont()
        indicator_font.setPointSize(10)
        indicator.setFont(indicator_font)
        indicator.setStyleSheet(f"color: {color};")
        indicator.setFixedWidth(16)
        header.addWidget(indicator)

        title_label = QLabel(title)
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setObjectName("columnTitle")
        header.addWidget(title_label)

        header.addStretch()

        # Count badge
        self._count_badge = QLabel("0")
        badge_font = QFont()
        badge_font.setPointSize(9)
        self._count_badge.setFont(badge_font)
        self._count_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._count_badge.setObjectName("countBadge")
        self._count_badge.setStyleSheet(
            f"background: {color}; color: #1e1e2e; border-radius: 8px; padding: 1px 8px;"
        )
        header.addWidget(self._count_badge)

        layout.addLayout(header)

        # Scroll area for task cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setObjectName(f"columnScroll_{status.value}")

        self._card_container = QWidget()
        self._card_layout = QVBoxLayout(self._card_container)
        self._card_layout.setContentsMargins(4, 4, 4, 4)
        self._card_layout.setSpacing(8)
        self._card_layout.addStretch()

        scroll.setWidget(self._card_container)
        layout.addWidget(scroll)

    def set_available_agents(self, agents: list[str]) -> None:
        """Store agent list for context menus on cards."""
        self._available_agents = list(agents)

    def set_tasks(self, tasks: list[Task], agent_colors: dict[str, str] | None = None) -> None:
        """Replace the cards in this column."""
        # Clear existing cards (keep the stretch)
        while self._card_layout.count() > 1:
            item = self._card_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for task in tasks:
            card = TaskCard(task)
            card.set_available_agents(self._available_agents)
            if agent_colors and task.owner in agent_colors:
                card.set_owner_color(agent_colors[task.owner])
            # Connect card signals to column signals
            card.context_status_change.connect(self.card_status_change)
            card.context_assign.connect(self.card_assign)
            card.context_delete.connect(self.card_delete)
            self._card_layout.insertWidget(self._card_layout.count() - 1, card)

        self._count_badge.setText(str(len(tasks)))


class TaskBoard(QWidget):
    """Kanban-style 3-column task board: Pending | In Progress | Completed."""

    task_create_requested = Signal(str, str, str)  # subject, description, owner
    task_status_change_requested = Signal(str, str)  # task_id, new_status
    task_assign_requested = Signal(str, str)  # task_id, agent_name (empty for unassign)
    task_delete_requested = Signal(str)  # task_id

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("taskBoard")
        self._available_agents: list[str] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(12)

        # Create task button
        form_row = QHBoxLayout()
        form_row.setSpacing(8)
        form_row.addStretch()

        add_btn = QPushButton("+ Add Task")
        add_btn.setObjectName("primary")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._on_open_create_dialog)
        form_row.addWidget(add_btn)

        outer.addLayout(form_row)

        # Kanban columns
        columns_layout = QHBoxLayout()
        columns_layout.setSpacing(12)

        self._columns: dict[TaskStatus, _Column] = {}
        for status in (TaskStatus.pending, TaskStatus.in_progress, TaskStatus.completed):
            col = _Column(status)
            # Connect column signals to board signals
            col.card_status_change.connect(self.task_status_change_requested)
            col.card_assign.connect(self.task_assign_requested)
            col.card_delete.connect(self.task_delete_requested)
            self._columns[status] = col
            columns_layout.addWidget(col, 1)

        outer.addLayout(columns_layout, 1)

        self._agent_colors: dict[str, str] = {}

    def _on_open_create_dialog(self) -> None:
        dialog = TaskCreateDialog(agents=self._available_agents, parent=self)
        dialog.task_submitted.connect(self._on_dialog_submitted)
        dialog.show()

    def _on_dialog_submitted(
        self, subject: str, description: str, owner: str, active_form: str
    ) -> None:
        self.task_create_requested.emit(subject, description, owner)

    def set_available_agents(self, agents: list[str]) -> None:
        """Store agent names for context menus and the create dialog."""
        self._available_agents = list(agents)
        for col in self._columns.values():
            col.set_available_agents(agents)

    def set_agent_colors(self, mapping: dict[str, str]) -> None:
        """Set a mapping from agent name -> color name for owner dots."""
        self._agent_colors = mapping

    def set_tasks(self, tasks: list[Task]) -> None:
        """Distribute tasks across columns by status."""
        buckets: dict[TaskStatus, list[Task]] = {
            TaskStatus.pending: [],
            TaskStatus.in_progress: [],
            TaskStatus.completed: [],
        }

        for task in tasks:
            if task.status in buckets:
                buckets[task.status].append(task)

        for status, column in self._columns.items():
            column.set_tasks(buckets[status], self._agent_colors)
