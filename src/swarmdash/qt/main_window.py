"""Main window for SwarmDash Qt GUI."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)


class SidebarButton(QPushButton):
    """A sidebar navigation button styled like a VS Code activity bar item."""

    def __init__(self, icon_text: str, tooltip: str, parent: QWidget | None = None):
        super().__init__(icon_text, parent)
        self.setObjectName("sidebar-btn")
        self.setToolTip(tooltip)
        self.setFixedWidth(56)
        self.setFixedHeight(48)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._active = False

    @property
    def active(self) -> bool:
        return self._active

    @active.setter
    def active(self, value: bool) -> None:
        self._active = value
        self.setProperty("active", value)
        self.style().unpolish(self)
        self.style().polish(self)


class SwarmDashWindow(QMainWindow):
    """Main application window with sidebar navigation and stacked panels."""

    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("SwarmDash")
        self.resize(1400, 900)
        self.setMinimumSize(900, 600)

        self._sidebar_buttons: list[SidebarButton] = []
        self._panel_count = 0

        self._elapsed = QElapsedTimer()
        self._elapsed.start()

        self._build_ui()

        # Timer to update the countdown label every second
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(1000)
        self._countdown_timer.timeout.connect(self._update_countdown)
        self._countdown_timer.start()

    def _build_ui(self) -> None:
        # Central widget container
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Sidebar ---
        self._sidebar = QWidget()
        self._sidebar.setObjectName("sidebar")
        self._sidebar.setFixedWidth(56)
        sidebar_layout = QVBoxLayout(self._sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        sidebar_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Logo / app name at top of sidebar
        logo = QLabel("SD")
        logo.setObjectName("sidebar-logo")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedHeight(48)
        sidebar_layout.addWidget(logo)

        # Separator line
        sep = QWidget()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #2e2f50;")
        sidebar_layout.addWidget(sep)

        # Button container (will be populated via add_panel)
        self._btn_container = QVBoxLayout()
        self._btn_container.setContentsMargins(0, 4, 0, 0)
        self._btn_container.setSpacing(0)
        sidebar_layout.addLayout(self._btn_container)

        # Push everything else to bottom
        sidebar_layout.addStretch()

        main_layout.addWidget(self._sidebar)

        # --- Content area ---
        self._stack = QStackedWidget()
        self._stack.setObjectName("content-stack")
        main_layout.addWidget(self._stack, 1)

        # --- Status bar ---
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)

        self._status_sessions = QLabel("Sessions: 0")
        self._status_active = QLabel("Active: 0")
        self._status_teams = QLabel("Teams: 0")

        self._status_bar.addWidget(self._status_sessions)
        self._status_bar.addWidget(self._status_active)
        self._status_bar.addWidget(self._status_teams)

        # Refresh indicator (right-aligned, before version label)
        self._refresh_label = QLabel("Refreshed just now")
        self._refresh_label.setStyleSheet("color: #808098; padding: 0 8px;")
        self._status_bar.addPermanentWidget(self._refresh_label)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("refreshBtn")
        refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_btn.setFixedHeight(22)
        refresh_btn.clicked.connect(self.refresh_requested.emit)
        self._status_bar.addPermanentWidget(refresh_btn)

        # Right-aligned version label
        version_label = QLabel("SwarmDash v0.1.0")
        self._status_bar.addPermanentWidget(version_label)

        self._setup_shortcuts()

    def _setup_shortcuts(self) -> None:
        """Register keyboard shortcuts for panel switching."""
        ctrl_1 = QShortcut(QKeySequence("Ctrl+1"), self)
        ctrl_1.activated.connect(lambda: self.set_view(0))

        ctrl_2 = QShortcut(QKeySequence("Ctrl+2"), self)
        ctrl_2.activated.connect(lambda: self.set_view(1))

        ctrl_3 = QShortcut(QKeySequence("Ctrl+3"), self)
        ctrl_3.activated.connect(lambda: self.set_view(2))

        ctrl_r = QShortcut(QKeySequence("Ctrl+R"), self)
        ctrl_r.activated.connect(self.refresh_requested.emit)

    def add_panel(self, widget: QWidget, icon: str, label: str) -> int:
        """Register a panel in the stacked widget with a sidebar button.

        Returns the panel index.
        """
        index = self._panel_count
        self._stack.addWidget(widget)

        btn = SidebarButton(icon, label)
        btn.clicked.connect(lambda checked, idx=index: self.set_view(idx))
        self._btn_container.addWidget(btn)
        self._sidebar_buttons.append(btn)

        # Activate first panel by default
        if index == 0:
            btn.active = True

        self._panel_count += 1
        return index

    def set_view(self, index: int) -> None:
        """Switch the visible panel and update sidebar button states."""
        if index < 0 or index >= self._panel_count:
            return
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._sidebar_buttons):
            btn.active = (i == index)

    def reset_refresh_countdown(self) -> None:
        """Reset the elapsed timer after a refresh completes."""
        self._elapsed.restart()
        self._refresh_label.setText("Refreshed just now")

    def _update_countdown(self) -> None:
        """Update the countdown label with time since last refresh."""
        elapsed_s = self._elapsed.elapsed() // 1000
        if elapsed_s < 1:
            self._refresh_label.setText("Refreshed just now")
        elif elapsed_s == 1:
            self._refresh_label.setText("Refreshed 1s ago")
        else:
            self._refresh_label.setText(f"Refreshed {elapsed_s}s ago")

    def update_status(
        self,
        session_count: int = 0,
        active_count: int = 0,
        team_count: int = 0,
    ) -> None:
        """Update status bar counters."""
        self._status_sessions.setText(f"Sessions: {session_count}")
        self._status_active.setText(f"Active: {active_count}")
        self._status_teams.setText(f"Teams: {team_count}")
