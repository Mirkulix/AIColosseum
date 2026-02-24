"""Activity feed panel: tail-follows session JSONL and displays parsed events."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from swarmdash.models import ActivityEvent, Session
from swarmdash.parsers.jsonl_parser import JsonlParser

logger = logging.getLogger(__name__)

# Maximum number of events to keep in the feed
MAX_FEED_ITEMS = 500

# Event type display colors
_EVENT_COLORS: dict[str, str] = {
    "tool_call": "#60a5fa",  # blue
    "text": "#e2e4f0",  # primary
    "progress": "#a78bfa",  # purple
    "turn_complete": "#4ade80",  # green
    "token_usage": "#facc15",  # yellow
}

# Event type icons (unicode)
_EVENT_ICONS: dict[str, str] = {
    "tool_call": "\u2692",  # hammer and wrench
    "text": "\u2709",  # envelope (text response)
    "progress": "\u21bb",  # clockwise arrow
    "turn_complete": "\u2713",  # check mark
    "token_usage": "\u25b6",  # play triangle
}


class ActivityWorker(QThread):
    """Background thread that tail-follows a JSONL file and emits parsed events."""

    new_event = Signal(object)  # ActivityEvent

    def __init__(self, jsonl_path: Path, session_id: str, parent=None):
        super().__init__(parent)
        self._path = jsonl_path
        self._session_id = session_id
        self._running = True

    def run(self) -> None:
        """Tail-follow the JSONL file, seeking to end and polling for new lines."""
        try:
            with open(self._path) as f:
                # Seek to end to only show new events
                f.seek(0, 2)
                while self._running:
                    line = f.readline()
                    if not line:
                        time.sleep(0.5)
                        continue
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    event = JsonlParser.parse_line(data)
                    if event:
                        event.session_id = self._session_id
                        self.new_event.emit(event)
        except Exception:
            logger.exception("ActivityWorker error reading %s", self._path)

    def stop(self) -> None:
        self._running = False


class ActivityEventWidget(QFrame):
    """A single event card in the activity feed."""

    def __init__(self, event: ActivityEvent, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("activity-event")
        self.setFrameShape(QFrame.Shape.NoFrame)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        # Event type icon
        color = _EVENT_COLORS.get(event.event_type, "#9395b0")
        icon_text = _EVENT_ICONS.get(event.event_type, "\u2022")
        icon_label = QLabel(icon_text)
        icon_label.setFixedWidth(20)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet(f"color: {color}; font-size: 14px;")
        layout.addWidget(icon_label)

        # Summary text
        summary_label = QLabel(event.summary)
        summary_label.setWordWrap(True)
        summary_label.setStyleSheet(f"color: {color}; font-size: 12px;")
        layout.addWidget(summary_label, 1)

        # Timestamp
        if event.timestamp:
            ts_str = event.timestamp.strftime("%H:%M:%S")
            ts_label = QLabel(ts_str)
            ts_label.setStyleSheet("color: #6b6d88; font-size: 11px;")
            ts_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            layout.addWidget(ts_label)


class ActivityPanel(QWidget):
    """Panel showing a live activity feed from session JSONL files."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("activityPanel")

        self._sessions: list[Session] = []
        self._worker: ActivityWorker | None = None
        self._find_jsonl_callback = None
        self._events: list[ActivityEventWidget] = []
        self._auto_scroll = True

        # Token usage totals
        self._total_input_tokens = 0
        self._total_output_tokens = 0
        self._total_cache_read = 0
        self._total_cache_create = 0

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # --- Top bar: session selector + filters ---
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        session_label = QLabel("Session:")
        lbl_font = QFont()
        lbl_font.setPointSize(11)
        lbl_font.setBold(True)
        session_label.setFont(lbl_font)
        top_bar.addWidget(session_label)

        self._session_combo = QComboBox()
        self._session_combo.setMinimumWidth(280)
        self._session_combo.setPlaceholderText("Select a session...")
        self._session_combo.currentIndexChanged.connect(self._on_session_selected)
        top_bar.addWidget(self._session_combo)

        top_bar.addStretch()

        # Filter checkboxes
        self._filter_tools = QCheckBox("Tools")
        self._filter_tools.setChecked(True)
        self._filter_tools.setObjectName("activity-filter")
        self._filter_tools.stateChanged.connect(self._apply_filters)
        top_bar.addWidget(self._filter_tools)

        self._filter_text = QCheckBox("Text")
        self._filter_text.setChecked(True)
        self._filter_text.setObjectName("activity-filter")
        self._filter_text.stateChanged.connect(self._apply_filters)
        top_bar.addWidget(self._filter_text)

        self._filter_progress = QCheckBox("Progress")
        self._filter_progress.setChecked(True)
        self._filter_progress.setObjectName("activity-filter")
        self._filter_progress.stateChanged.connect(self._apply_filters)
        top_bar.addWidget(self._filter_progress)

        layout.addLayout(top_bar)

        # --- Feed area ---
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setObjectName("activity-scroll")

        self._feed_container = QWidget()
        self._feed_layout = QVBoxLayout(self._feed_container)
        self._feed_layout.setContentsMargins(0, 0, 0, 0)
        self._feed_layout.setSpacing(2)
        self._feed_layout.addStretch()

        self._scroll_area.setWidget(self._feed_container)
        layout.addWidget(self._scroll_area, 1)

        # Placeholder when no session selected
        self._placeholder = QLabel("Select a session to view its activity feed")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_font = QFont()
        ph_font.setPointSize(13)
        self._placeholder.setFont(ph_font)
        self._placeholder.setStyleSheet("color: #666680;")
        layout.addWidget(self._placeholder)

        self._scroll_area.setVisible(False)

        # --- Token usage bar at bottom ---
        self._token_bar = QFrame()
        self._token_bar.setObjectName("activity-token-bar")
        self._token_bar.setFixedHeight(32)
        token_layout = QHBoxLayout(self._token_bar)
        token_layout.setContentsMargins(12, 4, 12, 4)
        token_layout.setSpacing(16)

        self._token_input_label = QLabel("In: 0")
        self._token_input_label.setStyleSheet("color: #60a5fa; font-size: 11px; font-weight: 600;")
        token_layout.addWidget(self._token_input_label)

        self._token_output_label = QLabel("Out: 0")
        self._token_output_label.setStyleSheet("color: #4ade80; font-size: 11px; font-weight: 600;")
        token_layout.addWidget(self._token_output_label)

        self._token_cache_label = QLabel("Cache: 0")
        self._token_cache_label.setStyleSheet("color: #a78bfa; font-size: 11px; font-weight: 600;")
        token_layout.addWidget(self._token_cache_label)

        token_layout.addStretch()

        self._token_total_label = QLabel("Total: 0")
        self._token_total_label.setStyleSheet("color: #e2e4f0; font-size: 11px; font-weight: 700;")
        token_layout.addWidget(self._token_total_label)

        self._token_bar.setVisible(False)
        layout.addWidget(self._token_bar)

    # --- Public API ---

    def set_sessions(self, sessions: list[Session]) -> None:
        """Update the session dropdown with the current session list."""
        self._sessions = list(sessions)
        current_idx = self._session_combo.currentIndex()
        current_data = self._session_combo.currentData() if current_idx >= 0 else None

        self._session_combo.blockSignals(True)
        self._session_combo.clear()

        for session in sessions:
            label = f"[{session.status.value}] {session.session_id[:8]}..."
            if session.first_prompt:
                prompt_preview = session.first_prompt[:40].replace("\n", " ")
                label += f" - {prompt_preview}"
            self._session_combo.addItem(label, session.session_id)

        # Restore selection
        if current_data:
            for i in range(self._session_combo.count()):
                if self._session_combo.itemData(i) == current_data:
                    self._session_combo.setCurrentIndex(i)
                    break

        self._session_combo.blockSignals(False)

    def set_find_jsonl_callback(self, callback) -> None:
        """Set the callback for finding JSONL files.

        callback(session_id, project_dir_name) -> Path | None
        """
        self._find_jsonl_callback = callback

    # --- Internal ---

    def _on_session_selected(self, index: int) -> None:
        """Handle session selection from the dropdown."""
        if index < 0 or index >= len(self._sessions):
            self._stop_worker()
            return

        session = self._sessions[index]
        self._start_following(session)

    def _start_following(self, session: Session) -> None:
        """Start tail-following the JSONL for the selected session."""
        self._stop_worker()
        self._clear_feed()

        if not self._find_jsonl_callback:
            return

        jsonl_path = self._find_jsonl_callback(session.session_id, session.project_dir_name)
        if not jsonl_path:
            sid_short = session.session_id[:8]
            self._placeholder.setText(f"No JSONL file found for session {sid_short}...")
            self._placeholder.setVisible(True)
            self._scroll_area.setVisible(False)
            self._token_bar.setVisible(False)
            return

        self._placeholder.setVisible(False)
        self._scroll_area.setVisible(True)
        self._token_bar.setVisible(True)

        self._worker = ActivityWorker(jsonl_path, session.session_id)
        self._worker.new_event.connect(self._on_new_event)
        self._worker.start()

    def _stop_worker(self) -> None:
        """Stop the current tail-follow worker if running."""
        if self._worker:
            self._worker.stop()
            if not self._worker.wait(3000):
                self._worker.terminate()
                self._worker.wait(1000)
            self._worker.deleteLater()
            self._worker = None

    def _clear_feed(self) -> None:
        """Remove all events from the feed."""
        for widget in self._events:
            self._feed_layout.removeWidget(widget)
            widget.deleteLater()
        self._events.clear()
        self._total_input_tokens = 0
        self._total_output_tokens = 0
        self._total_cache_read = 0
        self._total_cache_create = 0
        self._update_token_bar()

    def _on_new_event(self, event: ActivityEvent) -> None:
        """Handle a new event from the worker thread."""
        # Update token totals
        if event.event_type == "token_usage":
            self._total_input_tokens += event.details.get("input_tokens", 0)
            self._total_output_tokens += event.details.get("output_tokens", 0)
            self._total_cache_read += event.details.get("cache_read_tokens", 0)
            self._total_cache_create += event.details.get("cache_creation_tokens", 0)
            self._update_token_bar()

        # Check filters
        if not self._should_show(event):
            return

        # Create widget and add to feed
        widget = ActivityEventWidget(event)
        # Insert before the stretch item
        insert_idx = self._feed_layout.count() - 1
        self._feed_layout.insertWidget(insert_idx, widget)
        self._events.append(widget)

        # Trim old events
        while len(self._events) > MAX_FEED_ITEMS:
            old = self._events.pop(0)
            self._feed_layout.removeWidget(old)
            old.deleteLater()

        # Auto-scroll to bottom
        if self._auto_scroll:
            scrollbar = self._scroll_area.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def _should_show(self, event: ActivityEvent) -> bool:
        """Check if an event passes the current filter settings."""
        if event.event_type == "tool_call" and not self._filter_tools.isChecked():
            return False
        if event.event_type == "text" and not self._filter_text.isChecked():
            return False
        if event.event_type == "progress" and not self._filter_progress.isChecked():
            return False
        return True

    def _apply_filters(self) -> None:
        """Re-apply visibility filters to existing events."""
        # We don't store the event data on widgets, so filters only affect new events.
        # A full re-filter would require storing events; for now, filters apply going forward.
        pass

    def _update_token_bar(self) -> None:
        """Update the token usage summary bar."""
        self._token_input_label.setText(f"In: {self._total_input_tokens:,}")
        self._token_output_label.setText(f"Out: {self._total_output_tokens:,}")
        cache_total = self._total_cache_read + self._total_cache_create
        self._token_cache_label.setText(f"Cache: {cache_total:,}")
        total = self._total_input_tokens + self._total_output_tokens
        self._token_total_label.setText(f"Total: {total:,}")

    def cleanup(self) -> None:
        """Stop the worker thread. Call when the panel is being destroyed."""
        self._stop_worker()
