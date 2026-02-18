"""Sessions panel with live process list and selection support."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Session, SessionStatus
from swarmdash.qt.widgets.session_detail import SessionDetailPanel

# Status colors
_STATUS_COLORS: dict[SessionStatus, str] = {
    SessionStatus.active: "#4ade80",
    SessionStatus.idle: "#facc15",
    SessionStatus.dead: "#f87171",
}

_COLUMNS = [
    "",           # status dot
    "PID",
    "Project",
    "Status",
    "Uptime",
    "CPU%",
    "Memory",
    "Team",
    "Prompt",
]


def _format_uptime(seconds: int) -> str:
    """Format seconds into a human-readable duration string."""
    if seconds < 60:
        return f"{seconds}s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    remaining = minutes % 60
    if hours < 24:
        return f"{hours}h {remaining}m"
    days = hours // 24
    remaining_h = hours % 24
    return f"{days}d {remaining_h}h"


class SessionsPanel(QWidget):
    """Main sessions view with a session list and detail pane."""

    session_selected = Signal(object)  # emits Session

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sessionsPanel")
        self._sessions: list[Session] = []
        self._current_session: Session | None = None

        self._build_ui()

    # ---- UI construction ----

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("sessionsSplitter")

        # Left: session table
        self._table = self._build_table()
        splitter.addWidget(self._table)

        # Right: detail panel
        self._detail = SessionDetailPanel()
        splitter.addWidget(self._detail)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        layout.addWidget(splitter)

    def _build_table(self) -> QTableWidget:
        table = QTableWidget(0, len(_COLUMNS))
        table.setObjectName("sessionsTable")
        table.setHorizontalHeaderLabels(_COLUMNS)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)

        header = table.horizontalHeader()
        # Status dot column is small and fixed
        header.resizeSection(0, 28)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        # PID
        header.resizeSection(1, 70)
        # Project
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        # Status text
        header.resizeSection(3, 64)
        # Uptime
        header.resizeSection(4, 70)
        # CPU%
        header.resizeSection(5, 56)
        # Memory
        header.resizeSection(6, 72)
        # Team
        header.resizeSection(7, 100)
        # Prompt – stretch
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)

        table.currentCellChanged.connect(self._on_row_changed)
        return table

    @property
    def detail_panel(self) -> SessionDetailPanel:
        return self._detail

    # ---- Public API ----

    def set_sessions(self, sessions: list[Session]) -> None:
        """Replace table contents with a new list of sessions."""
        self._sessions = list(sessions)
        self._rebuild_rows()

    # ---- Internal ----

    def _rebuild_rows(self) -> None:
        table = self._table
        table.setRowCount(len(self._sessions))

        for row, session in enumerate(self._sessions):
            color_hex = _STATUS_COLORS.get(session.status, "#888888")
            color = QColor(color_hex)

            # Col 0: status dot (unicode circle)
            dot = QTableWidgetItem("\u25cf")
            dot.setForeground(QBrush(color))
            dot.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            dot_font = QFont()
            dot_font.setPixelSize(14)
            dot.setFont(dot_font)
            table.setItem(row, 0, dot)

            # Col 1: PID
            pid_item = QTableWidgetItem(str(session.pid))
            pid_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, 1, pid_item)

            # Col 2: Project (last component of project_path or cwd)
            project = session.cwd.rstrip("/").rsplit("/", 1)[-1] if session.cwd else ""
            table.setItem(row, 2, QTableWidgetItem(project))

            # Col 3: Status text
            status_item = QTableWidgetItem(session.status.value)
            status_item.setForeground(QBrush(color))
            table.setItem(row, 3, status_item)

            # Col 4: Uptime
            uptime_item = QTableWidgetItem(_format_uptime(session.uptime_seconds))
            align_rv = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            uptime_item.setTextAlignment(align_rv)
            table.setItem(row, 4, uptime_item)

            # Col 5: CPU%
            cpu_item = QTableWidgetItem(f"{session.cpu_percent:.1f}")
            cpu_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, 5, cpu_item)

            # Col 6: Memory (MB)
            mem_item = QTableWidgetItem(f"{session.memory_mb:.0f} MB")
            mem_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, 6, mem_item)

            # Col 7: Team
            table.setItem(row, 7, QTableWidgetItem(session.team_name))

            # Col 8: Prompt
            prompt_text = session.first_prompt.replace("\n", " ").strip()
            table.setItem(row, 8, QTableWidgetItem(prompt_text))

            # Row height
            table.setRowHeight(row, 32)

        # Re-select the previously selected session if it still exists
        if self._current_session:
            for i, s in enumerate(self._sessions):
                if s.session_id == self._current_session.session_id:
                    table.selectRow(i)
                    self._detail.set_session(s)
                    self._current_session = s
                    return
            # Previous selection is gone
            self._current_session = None
            self._detail.clear()

    def _on_row_changed(self, row: int, _col: int, _prev_row: int, _prev_col: int) -> None:
        if 0 <= row < len(self._sessions):
            session = self._sessions[row]
            self._current_session = session
            self._detail.set_session(session)
            self.session_selected.emit(session)
