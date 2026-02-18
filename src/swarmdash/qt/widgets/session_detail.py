"""Session detail panel showing full info for a selected session."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import Session, SessionStatus

# Status colors
_STATUS_COLORS: dict[SessionStatus, str] = {
    SessionStatus.active: "#4ade80",
    SessionStatus.idle: "#facc15",
    SessionStatus.dead: "#f87171",
}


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


def _format_last_activity(seconds: int) -> str:
    """Format last-activity seconds into a human-readable string."""
    if seconds == 0:
        return "just now"
    return f"{_format_uptime(seconds)} ago"


def _format_bytes(size: int) -> str:
    """Format byte size into a readable string."""
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _create_card(title: str, content_widget: QWidget) -> QWidget:
    """Create a styled card with a title header and content area."""
    card = QWidget()
    card.setObjectName("detailCard")
    card.setProperty("class", "card")

    layout = QVBoxLayout(card)
    layout.setContentsMargins(14, 12, 14, 14)
    layout.setSpacing(10)

    title_label = QLabel(title)
    title_label.setObjectName("cardTitle")
    title_font = QFont()
    title_font.setPixelSize(14)
    title_font.setBold(True)
    title_label.setFont(title_font)
    layout.addWidget(title_label)

    layout.addWidget(content_widget)

    return card


def _label(text: str = "", object_name: str = "") -> QLabel:
    """Create a QLabel with an optional object name."""
    lbl = QLabel(text)
    if object_name:
        lbl.setObjectName(object_name)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lbl


def _key_label(text: str) -> QLabel:
    """Create a label for a key/field name."""
    lbl = QLabel(text)
    lbl.setObjectName("detailKey")
    key_font = QFont()
    key_font.setPixelSize(11)
    lbl.setFont(key_font)
    return lbl


def _value_label(text: str = "") -> QLabel:
    """Create a label for a value."""
    lbl = QLabel(text)
    lbl.setObjectName("detailValue")
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    value_font = QFont()
    value_font.setPixelSize(12)
    lbl.setFont(value_font)
    return lbl


class SessionDetailPanel(QWidget):
    """Detail view for a selected session."""

    prompt_requested = Signal(str, str)  # session_id, prompt_text
    team_view_requested = Signal(str)  # team_name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sessionDetailPanel")

        self._session: Session | None = None
        self._build_ui()
        self.clear()

    # ---- UI construction ----

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Scroll area
        scroll = QScrollArea()
        scroll.setObjectName("sessionDetailScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        container.setObjectName("sessionDetailContainer")
        self._container_layout = QVBoxLayout(container)
        self._container_layout.setContentsMargins(12, 12, 12, 12)
        self._container_layout.setSpacing(12)

        # Placeholder shown when no session selected
        self._placeholder = QLabel("Select a session to view details")
        self._placeholder.setObjectName("sessionDetailPlaceholder")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder_font = QFont()
        placeholder_font.setPixelSize(13)
        self._placeholder.setFont(placeholder_font)

        # Card 1: Process Info
        self._process_card, self._process_fields = self._build_process_card()
        # Card 2: Resources
        self._resources_card, self._resources_fields = self._build_resources_card()
        # Card 3: Team
        self._team_card, self._team_fields = self._build_team_card()
        # Card 4: First Prompt
        self._prompt_card, self._prompt_text = self._build_prompt_card()
        # Card 5: Send Prompt
        self._send_prompt_card = self._build_send_prompt_card()

        self._container_layout.addWidget(self._placeholder)
        self._container_layout.addWidget(self._process_card)
        self._container_layout.addWidget(self._resources_card)
        self._container_layout.addWidget(self._team_card)
        self._container_layout.addWidget(self._prompt_card)
        self._container_layout.addWidget(self._send_prompt_card)
        self._container_layout.addStretch(1)

        scroll.setWidget(container)
        outer.addWidget(scroll)

    def _build_process_card(self) -> tuple[QWidget, dict[str, QLabel]]:
        content = QWidget()
        grid = QGridLayout(content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)

        fields: dict[str, QLabel] = {}

        rows = [
            ("PID", "pid"),
            ("Status", "status"),
            ("CWD", "cwd"),
            ("Started at", "started"),
            ("Uptime", "uptime"),
            ("Last activity", "activity"),
        ]
        for i, (label_text, key) in enumerate(rows):
            grid.addWidget(_key_label(label_text), i, 0, Qt.AlignmentFlag.AlignTop)
            val = _value_label()
            if key == "cwd":
                val.setWordWrap(True)
            fields[key] = val
            grid.addWidget(val, i, 1)

        grid.setColumnStretch(1, 1)
        return _create_card("Process Info", content), fields

    def _build_resources_card(self) -> tuple[QWidget, dict[str, QLabel | QProgressBar]]:
        content = QWidget()
        grid = QGridLayout(content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)

        fields: dict[str, QLabel | QProgressBar] = {}

        # CPU row with progress bar
        grid.addWidget(_key_label("CPU"), 0, 0)
        cpu_bar = QProgressBar()
        cpu_bar.setObjectName("cpuBar")
        cpu_bar.setRange(0, 100)
        cpu_bar.setTextVisible(True)
        cpu_bar.setFixedHeight(18)
        fields["cpu_bar"] = cpu_bar
        grid.addWidget(cpu_bar, 0, 1)

        # Memory
        grid.addWidget(_key_label("Memory"), 1, 0)
        mem_val = _value_label()
        fields["memory"] = mem_val
        grid.addWidget(mem_val, 1, 1)

        # Debug log size
        grid.addWidget(_key_label("Debug log"), 2, 0)
        log_val = _value_label()
        fields["debug_log"] = log_val
        grid.addWidget(log_val, 2, 1)

        grid.setColumnStretch(1, 1)
        return _create_card("Resources", content), fields

    def _build_team_card(self) -> tuple[QWidget, dict[str, QLabel | QPushButton]]:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        fields: dict[str, QLabel | QPushButton] = {}

        info_grid = QGridLayout()
        info_grid.setHorizontalSpacing(16)
        info_grid.setVerticalSpacing(6)

        info_grid.addWidget(_key_label("Team"), 0, 0)
        team_name = _value_label()
        fields["team_name"] = team_name
        info_grid.addWidget(team_name, 0, 1)

        info_grid.addWidget(_key_label("Description"), 1, 0)
        team_desc = _value_label()
        team_desc.setWordWrap(True)
        fields["team_desc"] = team_desc
        info_grid.addWidget(team_desc, 1, 1)

        info_grid.setColumnStretch(1, 1)
        layout.addLayout(info_grid)

        open_btn = QPushButton("Open Team View")
        open_btn.setObjectName("openTeamButton")
        fields["open_btn"] = open_btn
        layout.addWidget(open_btn, alignment=Qt.AlignmentFlag.AlignLeft)

        return _create_card("Team", content), fields

    def _build_prompt_card(self) -> tuple[QWidget, QPlainTextEdit]:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        prompt_text = QPlainTextEdit()
        prompt_text.setObjectName("promptText")
        prompt_text.setReadOnly(True)
        prompt_text.setMinimumHeight(80)
        prompt_text.setMaximumHeight(200)

        layout.addWidget(prompt_text)
        return _create_card("First Prompt", content), prompt_text

    def _build_send_prompt_card(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Input area
        self._send_prompt_input = QPlainTextEdit()
        self._send_prompt_input.setObjectName("sendPromptInput")
        self._send_prompt_input.setPlaceholderText("Type a prompt to send...")
        self._send_prompt_input.setMinimumHeight(60)
        self._send_prompt_input.setMaximumHeight(120)
        layout.addWidget(self._send_prompt_input)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._send_btn = QPushButton("Send")
        self._send_btn.setObjectName("primary")
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.clicked.connect(self._on_send_prompt)
        btn_row.addWidget(self._send_btn)

        self._send_status = QLabel("")
        self._send_status.setObjectName("sendPromptStatus")
        self._send_status.setStyleSheet("color: #9395b0;")
        btn_row.addWidget(self._send_status)
        btn_row.addStretch()

        layout.addLayout(btn_row)

        # Output area (hidden until prompt is sent)
        self._send_prompt_output = QPlainTextEdit()
        self._send_prompt_output.setObjectName("sendPromptOutput")
        self._send_prompt_output.setReadOnly(True)
        self._send_prompt_output.setMinimumHeight(80)
        self._send_prompt_output.setMaximumHeight(300)
        self._send_prompt_output.setVisible(False)
        layout.addWidget(self._send_prompt_output)

        return _create_card("Send Prompt", content)

    def _on_send_prompt(self) -> None:
        if not self._session:
            return
        text = self._send_prompt_input.toPlainText().strip()
        if not text:
            return
        self._send_btn.setEnabled(False)
        self._send_status.setText("Sending...")
        self._send_status.setStyleSheet("color: #facc15;")
        self._send_prompt_output.clear()
        self._send_prompt_output.setVisible(True)
        self.prompt_requested.emit(self._session.session_id, text)

    # ---- Public API ----

    def set_session(self, session: Session) -> None:
        """Update the panel with the given session's data."""
        self._session = session
        self._placeholder.setVisible(False)
        self._process_card.setVisible(True)
        self._resources_card.setVisible(True)
        self._prompt_card.setVisible(True)

        # Process Info
        pf = self._process_fields
        pf["pid"].setText(str(session.pid))

        status_color = _STATUS_COLORS.get(session.status, "#888888")
        pf["status"].setText(session.status.value)
        pf["status"].setStyleSheet(f"color: {status_color}; font-weight: bold;")

        pf["cwd"].setText(session.cwd or "(unknown)")
        pf["started"].setText(session.started_at or "(unknown)")
        pf["uptime"].setText(_format_uptime(session.uptime_seconds))
        pf["activity"].setText(_format_last_activity(session.last_activity_seconds))

        # Resources
        rf = self._resources_fields
        cpu_val = min(int(session.cpu_percent), 100)
        cpu_bar: QProgressBar = rf["cpu_bar"]  # type: ignore[assignment]
        cpu_bar.setValue(cpu_val)
        cpu_bar.setFormat(f"{session.cpu_percent:.1f}%")

        rf["memory"].setText(f"{session.memory_mb:.1f} MB")  # type: ignore[union-attr]
        rf["debug_log"].setText(_format_bytes(session.debug_log_size))  # type: ignore[union-attr]

        # Team card: show only if team is set
        has_team = bool(session.team_name)
        self._team_card.setVisible(has_team)
        if has_team:
            tf = self._team_fields
            tf["team_name"].setText(session.team_name)  # type: ignore[union-attr]
            tf["team_desc"].setText("")  # type: ignore[union-attr]

        # First Prompt
        self._prompt_text.setPlainText(session.first_prompt or "(no prompt captured)")

        # Send Prompt card - always visible when session is selected
        self._send_prompt_card.setVisible(True)

        # Connect "Open Team View" button
        open_btn: QPushButton = self._team_fields["open_btn"]  # type: ignore[assignment]
        try:
            open_btn.clicked.disconnect()
        except RuntimeError:
            pass
        if has_team:
            open_btn.clicked.connect(
                lambda: self.team_view_requested.emit(session.team_name)
            )

    def append_prompt_output(self, line: str) -> None:
        """Append a line of streamed output from the prompt subprocess."""
        self._send_prompt_output.setVisible(True)
        self._send_prompt_output.appendPlainText(line)

    def set_prompt_completed(self, return_code: int) -> None:
        """Mark the prompt as completed."""
        self._send_btn.setEnabled(True)
        if return_code == 0:
            self._send_status.setText("Done")
            self._send_status.setStyleSheet("color: #4ade80;")
        else:
            self._send_status.setText(f"Exit code {return_code}")
            self._send_status.setStyleSheet("color: #f87171;")

    def set_prompt_error(self, message: str) -> None:
        """Show an error from the prompt subprocess."""
        self._send_btn.setEnabled(True)
        self._send_status.setText(f"Error: {message}")
        self._send_status.setStyleSheet("color: #f87171;")

    def clear(self) -> None:
        """Reset to the empty placeholder state."""
        self._session = None
        self._placeholder.setVisible(True)
        self._process_card.setVisible(False)
        self._resources_card.setVisible(False)
        self._team_card.setVisible(False)
        self._prompt_card.setVisible(False)
        self._send_prompt_card.setVisible(False)
