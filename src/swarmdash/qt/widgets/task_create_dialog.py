"""Dialog for creating a new task with full details."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class TaskCreateDialog(QDialog):
    """Dialog for creating a new task with subject, description, owner, and active_form."""

    task_submitted = Signal(str, str, str, str)  # subject, description, owner, active_form

    def __init__(
        self,
        agents: list[str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create Task")
        self.setMinimumWidth(420)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Title
        title = QLabel("New Task")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        # Subject
        layout.addWidget(self._make_label("Subject"))
        self._subject = QLineEdit()
        self._subject.setPlaceholderText("Brief task title...")
        layout.addWidget(self._subject)

        # Description
        layout.addWidget(self._make_label("Description"))
        self._description = QPlainTextEdit()
        self._description.setPlaceholderText("Detailed description of what needs to be done...")
        self._description.setMaximumHeight(120)
        layout.addWidget(self._description)

        # Owner
        layout.addWidget(self._make_label("Assign to"))
        self._owner = QComboBox()
        self._owner.addItem("(Unassigned)", "")
        for agent in agents or []:
            self._owner.addItem(agent, agent)
        layout.addWidget(self._owner)

        # Active form
        layout.addWidget(self._make_label("Active form (spinner text)"))
        self._active_form = QLineEdit()
        self._active_form.setPlaceholderText('e.g. "Running tests"')
        layout.addWidget(self._active_form)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        create_btn = QPushButton("Create")
        create_btn.setObjectName("primary")
        create_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        create_btn.clicked.connect(self._on_create)
        btn_row.addWidget(create_btn)

        layout.addLayout(btn_row)

        # Focus subject field
        self._subject.setFocus()

    @staticmethod
    def _make_label(text: str) -> QLabel:
        label = QLabel(text)
        label_font = QFont()
        label_font.setPointSize(11)
        label_font.setBold(True)
        label.setFont(label_font)
        label.setStyleSheet("color: #9395b0;")
        return label

    def _on_create(self) -> None:
        subject = self._subject.text().strip()
        if not subject:
            return
        description = self._description.toPlainText().strip()
        owner = self._owner.currentData() or ""
        active_form = self._active_form.text().strip()
        self.task_submitted.emit(subject, description, owner, active_form)
        self.accept()
