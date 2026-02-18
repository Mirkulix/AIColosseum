"""Kanban-style task board with Pending / In Progress / Completed columns."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Task, TaskStatus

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


class TaskCard(QWidget):
    """A card representing a single task in the kanban board."""

    def __init__(self, task: Task, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("taskCard")
        self.setProperty("class", "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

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

    def __init__(self, status: TaskStatus, parent: QWidget | None = None):
        super().__init__(parent)
        self._status = status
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
            f"background: {color}; color: #1e1e2e; "
            f"border-radius: 8px; padding: 1px 8px;"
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

    def set_tasks(self, tasks: list[Task], agent_colors: dict[str, str] | None = None) -> None:
        """Replace the cards in this column."""
        # Clear existing cards (keep the stretch)
        while self._card_layout.count() > 1:
            item = self._card_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for task in tasks:
            card = TaskCard(task)
            if agent_colors and task.owner in agent_colors:
                card.set_owner_color(agent_colors[task.owner])
            self._card_layout.insertWidget(self._card_layout.count() - 1, card)

        self._count_badge.setText(str(len(tasks)))


class TaskBoard(QWidget):
    """Kanban-style 3-column task board: Pending | In Progress | Completed."""

    task_create_requested = Signal(str, str)  # subject, description

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("taskBoard")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(12)

        # Create task form
        form_row = QHBoxLayout()
        form_row.setSpacing(8)

        self._task_input = QLineEdit()
        self._task_input.setPlaceholderText("New task subject...")
        self._task_input.returnPressed.connect(self._on_create_task)
        form_row.addWidget(self._task_input, 1)

        add_btn = QPushButton("+ Add Task")
        add_btn.setObjectName("primary")
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._on_create_task)
        form_row.addWidget(add_btn)

        outer.addLayout(form_row)

        # Kanban columns
        columns_layout = QHBoxLayout()
        columns_layout.setSpacing(12)

        self._columns: dict[TaskStatus, _Column] = {}
        for status in (TaskStatus.pending, TaskStatus.in_progress, TaskStatus.completed):
            col = _Column(status)
            self._columns[status] = col
            columns_layout.addWidget(col, 1)

        outer.addLayout(columns_layout, 1)

        self._agent_colors: dict[str, str] = {}

    def _on_create_task(self) -> None:
        subject = self._task_input.text().strip()
        if not subject:
            return
        self.task_create_requested.emit(subject, "")
        self._task_input.clear()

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
