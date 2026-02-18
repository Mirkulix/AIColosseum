"""Main window for SwarmDash Qt GUI."""

from __future__ import annotations

from PySide6.QtCore import Qt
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

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("SwarmDash")
        self.resize(1400, 900)
        self.setMinimumSize(900, 600)

        self._sidebar_buttons: list[SidebarButton] = []
        self._panel_count = 0

        self._build_ui()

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

        # Right-aligned version label
        version_label = QLabel("SwarmDash v0.1.0")
        self._status_bar.addPermanentWidget(version_label)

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
