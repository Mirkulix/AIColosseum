"""Agent detail panel showing full info, tasks, and messages for a single agent."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Agent, AgentStatus, InboxMessage, Task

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

TASK_STATUS_COLORS: dict[str, str] = {
    "pending": "#facc15",
    "in_progress": "#4ade80",
    "completed": "#60a5fa",
    "deleted": "#f87171",
}


def _resolve_color(name: str) -> str:
    return AGENT_COLORS.get(name.lower(), DEFAULT_COLOR)


class _SectionCard(QWidget):
    """A titled section card used within the detail panel."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sectionCard")
        self.setProperty("class", "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 16, 16, 16)
        self._layout.setSpacing(8)

        title_label = QLabel(title)
        title_font = QFont()
        title_font.setPointSize(13)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setObjectName("sectionTitle")
        self._layout.addWidget(title_label)

    def content_layout(self) -> QVBoxLayout:
        return self._layout


class AgentDetailPanel(QWidget):
    """Full detail view for a single agent with info, tasks, and messages."""

    back_requested = Signal()
    message_send_requested = Signal(str, str)  # agent_name, text

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("agentDetailPanel")
        self._current_agent_name: str = ""

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Back button bar
        back_bar = QHBoxLayout()
        back_bar.setContentsMargins(12, 8, 12, 4)

        self._back_btn = QPushButton("\u2190 Back to Team")
        self._back_btn.setObjectName("backButton")
        self._back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_btn.setFixedHeight(28)
        back_font = QFont()
        back_font.setPointSize(10)
        self._back_btn.setFont(back_font)
        self._back_btn.clicked.connect(self.back_requested.emit)
        back_bar.addWidget(self._back_btn)
        back_bar.addStretch()

        outer.addLayout(back_bar)

        # Scroll area for content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setObjectName("agentDetailScroll")

        self._container = QWidget()
        self._container.setObjectName("agentDetailContainer")
        self._content_layout = QVBoxLayout(self._container)
        self._content_layout.setContentsMargins(12, 8, 12, 12)
        self._content_layout.setSpacing(12)

        # Placeholder
        self._placeholder = QLabel("Select an agent to view details")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_font = QFont()
        ph_font.setPointSize(12)
        self._placeholder.setFont(ph_font)
        self._placeholder.setStyleSheet("color: #666680;")
        self._content_layout.addWidget(self._placeholder)
        self._content_layout.addStretch()

        scroll.setWidget(self._container)
        outer.addWidget(scroll)

    def set_agent(
        self,
        agent: Agent,
        tasks: list[Task],
        messages: list[InboxMessage],
    ) -> None:
        """Populate the detail view for the given agent."""
        self._clear()
        self._placeholder.setVisible(False)
        self._current_agent_name = agent.name

        hex_color = _resolve_color(agent.color)

        # --- Section 1: Agent Info ---
        info_card = _SectionCard("Agent Info")
        cl = info_card.content_layout()

        info_rows = [
            ("Name", agent.name),
            ("Type", agent.agent_type),
            ("Model", agent.model or "—"),
            ("Status", agent.status.value.replace("_", " ").title()),
            ("Working Dir", agent.cwd or "—"),
            ("Backend", agent.backend_type or "—"),
        ]
        if agent.joined_at:
            from datetime import datetime, timezone

            try:
                dt = datetime.fromtimestamp(agent.joined_at / 1000, tz=timezone.utc)
                info_rows.append(("Joined", dt.strftime("%Y-%m-%d %H:%M UTC")))
            except (OSError, ValueError):
                info_rows.append(("Joined", str(agent.joined_at)))

        for label_text, value_text in info_rows:
            row = QHBoxLayout()
            row.setSpacing(12)

            label = QLabel(label_text)
            label_font = QFont()
            label_font.setPointSize(10)
            label_font.setBold(True)
            label.setFont(label_font)
            label.setFixedWidth(90)
            label.setStyleSheet("color: #a0a0b0;")
            row.addWidget(label)

            value = QLabel(value_text)
            value_font = QFont()
            value_font.setPointSize(10)
            value.setFont(value_font)
            value.setWordWrap(True)
            row.addWidget(value, 1)

            cl.addLayout(row)

        # Color indicator stripe at top of info card
        if hex_color != DEFAULT_COLOR:
            info_card.setStyleSheet(f"border-top: 3px solid {hex_color};")

        self._content_layout.addWidget(info_card)

        # --- Section 2: Tasks ---
        tasks_card = _SectionCard(f"Tasks ({len(tasks)})")
        tcl = tasks_card.content_layout()

        if tasks:
            for task in tasks:
                task_row = QHBoxLayout()
                task_row.setSpacing(8)

                # Status dot
                status_color = TASK_STATUS_COLORS.get(task.status.value, DEFAULT_COLOR)
                dot = QLabel("\u25cf")
                dot_font = QFont()
                dot_font.setPointSize(8)
                dot.setFont(dot_font)
                dot.setStyleSheet(f"color: {status_color};")
                dot.setFixedWidth(14)
                task_row.addWidget(dot)

                # Task subject
                subj = QLabel(f"#{task.id} {task.subject}")
                subj_font = QFont()
                subj_font.setPointSize(10)
                subj.setFont(subj_font)
                subj.setWordWrap(True)
                task_row.addWidget(subj, 1)

                # Status label
                status_label = QLabel(task.status.value.replace("_", " ").title())
                sl_font = QFont()
                sl_font.setPointSize(9)
                status_label.setFont(sl_font)
                status_label.setStyleSheet(f"color: {status_color};")
                task_row.addWidget(status_label)

                tcl.addLayout(task_row)
        else:
            no_tasks = QLabel("No tasks assigned")
            no_tasks_font = QFont()
            no_tasks_font.setPointSize(10)
            no_tasks.setFont(no_tasks_font)
            no_tasks.setStyleSheet("color: #666680;")
            tcl.addWidget(no_tasks)

        self._content_layout.addWidget(tasks_card)

        # --- Section 3: Messages ---
        messages_card = _SectionCard(f"Messages ({len(messages)})")
        mcl = messages_card.content_layout()

        if messages:
            for msg in messages:
                msg_widget = QWidget()
                msg_widget.setObjectName("messageItem")
                msg_layout = QVBoxLayout(msg_widget)
                msg_layout.setContentsMargins(8, 8, 8, 8)
                msg_layout.setSpacing(2)

                # Header: from + timestamp
                header_row = QHBoxLayout()
                header_row.setSpacing(8)

                from_label = QLabel(msg.from_agent)
                from_font = QFont()
                from_font.setPointSize(10)
                from_font.setBold(True)
                from_label.setFont(from_font)
                if msg.color:
                    msg_hex = _resolve_color(msg.color)
                    from_label.setStyleSheet(f"color: {msg_hex};")
                header_row.addWidget(from_label)

                header_row.addStretch()

                if msg.timestamp:
                    ts_label = QLabel(msg.timestamp)
                    ts_font = QFont()
                    ts_font.setPointSize(9)
                    ts_label.setFont(ts_font)
                    ts_label.setStyleSheet("color: #808098;")
                    header_row.addWidget(ts_label)

                msg_layout.addLayout(header_row)

                # Content
                text = msg.text
                if len(text) > 300:
                    text = text[:297] + "..."
                content_label = QLabel(text)
                content_font = QFont()
                content_font.setPointSize(10)
                content_label.setFont(content_font)
                content_label.setWordWrap(True)
                msg_layout.addWidget(content_label)

                mcl.addWidget(msg_widget)
        else:
            no_msgs = QLabel("No messages")
            no_msgs_font = QFont()
            no_msgs_font.setPointSize(10)
            no_msgs.setFont(no_msgs_font)
            no_msgs.setStyleSheet("color: #666680;")
            mcl.addWidget(no_msgs)

        self._content_layout.addWidget(messages_card)

        # --- Section 4: Send Message ---
        send_card = _SectionCard("Send Message")
        scl = send_card.content_layout()

        self._msg_input = QPlainTextEdit()
        self._msg_input.setPlaceholderText("Type a message to this agent...")
        self._msg_input.setMaximumHeight(80)
        self._msg_input.setObjectName("messageInput")
        scl.addWidget(self._msg_input)

        send_row = QHBoxLayout()
        send_row.setSpacing(8)

        self._send_status = QLabel("")
        status_font = QFont()
        status_font.setPointSize(9)
        self._send_status.setFont(status_font)
        self._send_status.setStyleSheet("color: #9395b0;")
        send_row.addWidget(self._send_status, 1)

        self._send_btn = QPushButton("Send Message")
        self._send_btn.setObjectName("primary")
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.clicked.connect(self._on_send_message)
        send_row.addWidget(self._send_btn)

        scl.addLayout(send_row)

        self._content_layout.addWidget(send_card)
        self._content_layout.addStretch()

    def _on_send_message(self) -> None:
        """Emit the message_send_requested signal and clear input."""
        text = self._msg_input.toPlainText().strip()
        if not text or not self._current_agent_name:
            return
        self.message_send_requested.emit(self._current_agent_name, text)
        self._msg_input.clear()
        self._send_status.setText("Message sent!")
        self._send_status.setStyleSheet("color: #4ade80;")

    def _clear(self) -> None:
        """Remove all section widgets from the content layout."""
        while self._content_layout.count() > 1:
            item = self._content_layout.takeAt(self._content_layout.count() - 1)
            if item.widget() and item.widget() is not self._placeholder:
                item.widget().deleteLater()
        # Also remove remaining items except placeholder
        items_to_remove = []
        for i in range(self._content_layout.count()):
            item = self._content_layout.itemAt(i)
            if item and item.widget() and item.widget() is not self._placeholder:
                items_to_remove.append(i)
        for i in reversed(items_to_remove):
            item = self._content_layout.takeAt(i)
            if item.widget():
                item.widget().deleteLater()
