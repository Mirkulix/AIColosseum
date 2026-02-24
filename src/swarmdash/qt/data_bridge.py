"""Qt data bridge: periodic refresh of SwarmState with Qt signals."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from swarmdash.models import InboxMessage, Task
from swarmdash.state import SwarmState
from swarmdash.watcher import SwarmWatcher

logger = logging.getLogger(__name__)


class PromptWorker(QThread):
    """Background thread that runs a claude prompt subprocess and streams output."""

    output_line = Signal(str)
    finished_signal = Signal(int)  # return code
    error_signal = Signal(str)

    def __init__(
        self,
        watcher: SwarmWatcher,
        session_id: str,
        prompt: str,
        cwd: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._watcher = watcher
        self._session_id = session_id
        self._prompt = prompt
        self._cwd = cwd

    def run(self) -> None:
        try:
            proc = self._watcher.send_prompt_to_session(self._session_id, self._prompt, self._cwd)
            for line in proc.stdout:  # type: ignore[union-attr]
                self.output_line.emit(line.rstrip("\n"))
            proc.wait()
            self.finished_signal.emit(proc.returncode)
        except Exception as e:
            self.error_signal.emit(str(e))


class SwarmDataBridge(QObject):
    """Bridges SwarmState data into the Qt signal/slot world.

    Periodically refreshes state from disk and emits signals when data changes.
    """

    sessions_updated = Signal(list)  # list[Session]
    team_updated = Signal(object, list)  # Team | None, list[Task]
    teams_discovered = Signal(list)  # list[str]
    status_updated = Signal(dict)  # summary dict

    # Prompt control signals
    prompt_output = Signal(str, str)  # session_id, line
    prompt_completed = Signal(str, int)  # session_id, return_code
    prompt_error = Signal(str, str)  # session_id, message

    # Refresh lifecycle signal
    refreshed = Signal()  # emitted after each successful refresh

    # Task creation signal
    task_created = Signal(str, object)  # team_name, Task

    # Task management signals
    task_updated = Signal(str, object)  # team_name, Task
    task_deleted = Signal(str, str)  # team_name, task_id

    # Message sent signal
    message_sent = Signal(str, str)  # team_name, agent_name

    def __init__(
        self,
        claude_dir: Path | None = None,
        team_name: str | None = None,
        interval_ms: int = 2000,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        watcher = SwarmWatcher(claude_dir or Path.home() / ".claude")
        self._state = SwarmState(watcher, team_name=team_name)
        self._interval_ms = interval_ms

        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._refresh)

        self._prompt_workers: dict[str, PromptWorker] = {}

    @property
    def state(self) -> SwarmState:
        return self._state

    def start(self) -> None:
        """Perform an initial refresh and start the periodic timer."""
        self._refresh()
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        for worker in list(self._prompt_workers.values()):
            worker.wait(2000)
        self._prompt_workers.clear()

    def force_refresh(self) -> None:
        """Perform an immediate refresh and restart the timer."""
        self._timer.stop()
        self._refresh()
        self._timer.start()

    def set_team(self, team_name: str | None) -> None:
        """Switch the observed team and force a refresh."""
        self._state._team_name = team_name
        self._refresh()

    def get_agent_tasks(self, agent_name: str) -> list[Task]:
        return self._state.get_agent_tasks(agent_name)

    def get_agent_messages(self, agent_name: str) -> list[InboxMessage]:
        return self._state.get_agent_messages(agent_name)

    def get_all_agent_messages(self, team_name: str) -> dict[str, list[InboxMessage]]:
        """Get all agent messages for the current team."""
        return dict(self._state.messages)

    def get_available_teams(self) -> list[str]:
        session_teams = [
            s.team_name for s in self._state.sessions if s.team_name
        ]
        return self._state.watcher.discover_teams(session_teams=session_teams)

    def find_session_jsonl(self, session_id: str, project_dir_name: str) -> Path | None:
        """Find the JSONL file for a session. Delegates to watcher."""
        return self._state.watcher.find_session_jsonl(session_id, project_dir_name)

    def send_prompt(self, session_id: str, prompt: str) -> None:
        """Send a prompt to a running Claude Code session."""
        # Validate session_id looks like a UUID
        try:
            uuid.UUID(session_id)
        except ValueError:
            self.prompt_error.emit(session_id, f"Invalid session ID: {session_id}")
            return

        # Find session cwd
        cwd = None
        for s in self._state.sessions:
            if s.session_id == session_id:
                cwd = s.cwd
                break

        worker = PromptWorker(self._state.watcher, session_id, prompt, cwd=cwd, parent=self)
        sid = session_id  # capture for lambdas
        worker.output_line.connect(lambda line: self.prompt_output.emit(sid, line))
        worker.finished_signal.connect(lambda rc: self._on_prompt_done(sid, rc))
        worker.error_signal.connect(lambda msg: self.prompt_error.emit(sid, msg))

        self._prompt_workers[session_id] = worker
        worker.start()

    def _on_prompt_done(self, session_id: str, return_code: int) -> None:
        self._prompt_workers.pop(session_id, None)
        self.prompt_completed.emit(session_id, return_code)

    def create_task(
        self, team_name: str, subject: str, description: str = "", owner: str = ""
    ) -> None:
        """Create a new task for a team."""
        try:
            task = self._state.watcher.create_task(team_name, subject, description, owner)
            self.task_created.emit(team_name, task)
            self._refresh()
        except Exception as e:
            logger.exception(f"Failed to create task: {e}")

    def update_task(
        self,
        team_name: str,
        task_id: str,
        **kwargs,
    ) -> None:
        """Update an existing task's fields."""
        try:
            task = self._state.watcher.update_task(team_name, task_id, **kwargs)
            if task:
                self.task_updated.emit(team_name, task)
                self._refresh()
        except Exception as e:
            logger.exception(f"Failed to update task: {e}")

    def delete_task(self, team_name: str, task_id: str) -> None:
        """Mark a task as deleted."""
        try:
            success = self._state.watcher.delete_task(team_name, task_id)
            if success:
                self.task_deleted.emit(team_name, task_id)
                self._refresh()
        except Exception as e:
            logger.exception(f"Failed to delete task: {e}")

    def send_message_to_agent(self, team_name: str, agent_name: str, text: str) -> None:
        """Send a message to an agent's inbox."""
        try:
            self._state.watcher.send_inbox_message(team_name, agent_name, "swarmdash", text)
            self.message_sent.emit(team_name, agent_name)
            self._refresh()
        except Exception as e:
            logger.exception(f"Failed to send message: {e}")

    def _refresh(self) -> None:
        """Reload state and emit signals."""
        try:
            self._state.refresh()
        except Exception:
            logger.exception("Error refreshing swarm state")
            return

        self.sessions_updated.emit(self._state.sessions)
        self.team_updated.emit(self._state.team, self._state.active_tasks)
        self.status_updated.emit(self._state.summary())

        # Emit discovered teams so the selector can update
        teams = self.get_available_teams()
        self.teams_discovered.emit(teams)

        self.refreshed.emit()
