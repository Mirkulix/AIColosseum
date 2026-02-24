"""Tests for the Qt data bridge."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QApplication

from swarmdash.qt.data_bridge import SwarmDataBridge


@pytest.fixture(scope="session")
def qapp():
    """Create a QApplication instance for the entire test session."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def mock_claude_dir(tmp_path: Path) -> Path:
    """Create a mock ~/.claude directory structure for data bridge tests."""
    teams_dir = tmp_path / "teams" / "test-team"
    teams_dir.mkdir(parents=True)
    tasks_dir = tmp_path / "tasks" / "test-team"
    tasks_dir.mkdir(parents=True)
    inboxes_dir = teams_dir / "inboxes"
    inboxes_dir.mkdir()

    # Write team config
    config = {
        "name": "test-team",
        "description": "A test team",
        "createdAt": 1000000,
        "leadAgentId": "lead@test-team",
        "members": [
            {
                "agentId": "lead@test-team",
                "name": "lead",
                "agentType": "team-lead",
                "model": "claude-opus-4-6",
                "joinedAt": 1000000,
                "cwd": "/tmp",
            },
            {
                "agentId": "coder@test-team",
                "name": "coder",
                "agentType": "general-purpose",
                "model": "claude-sonnet-4-6",
                "color": "green",
                "joinedAt": 1000001,
                "cwd": "/tmp",
            },
        ],
    }
    (teams_dir / "config.json").write_text(json.dumps(config))

    # Write a task
    task1 = {
        "id": "1",
        "subject": "Plan architecture",
        "status": "completed",
        "owner": "lead",
        "blocks": [],
        "blockedBy": [],
    }
    (tasks_dir / "1.json").write_text(json.dumps(task1))

    # Write inbox for coder
    inbox = [
        {
            "from": "lead",
            "text": "Start coding",
            "timestamp": "2026-01-01T00:00:00Z",
            "color": "red",
            "read": True,
        }
    ]
    (inboxes_dir / "coder.json").write_text(json.dumps(inbox))

    return tmp_path



def test_create_task_delegates_to_watcher(qapp, mock_claude_dir: Path):
    """Verify create_task writes a task JSON file via the watcher."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    # Spy on the task_created signal
    created_signals = []
    bridge.task_created.connect(lambda team, task: created_signals.append((team, task)))

    bridge.create_task("test-team", "Bridge test task", "A task from tests", "coder")

    # Verify the task JSON was written to disk
    task_file = mock_claude_dir / "tasks" / "test-team" / "2.json"
    assert task_file.exists(), f"Expected task file at {task_file}"
    data = json.loads(task_file.read_text())
    assert data["subject"] == "Bridge test task"
    assert data["description"] == "A task from tests"
    assert data["owner"] == "coder"
    assert data["status"] == "pending"

    # Verify the signal was emitted
    assert len(created_signals) == 1
    team_name, task = created_signals[0]
    assert team_name == "test-team"
    assert task.subject == "Bridge test task"
    assert task.id == "2"


def test_send_prompt_rejects_invalid_session_id(qapp, mock_claude_dir: Path):
    """Verify send_prompt emits prompt_error for non-UUID session IDs."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    # Spy on the prompt_error signal
    errors = []
    bridge.prompt_error.connect(lambda sid, msg: errors.append((sid, msg)))

    bridge.send_prompt("not-a-uuid", "Hello")

    assert len(errors) == 1
    sid, msg = errors[0]
    assert sid == "not-a-uuid"
    assert "Invalid session ID" in msg


def test_send_prompt_rejects_empty_string(qapp, mock_claude_dir: Path):
    """Verify send_prompt emits prompt_error for empty session ID."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    errors = []
    bridge.prompt_error.connect(lambda sid, msg: errors.append((sid, msg)))

    bridge.send_prompt("", "Hello")

    assert len(errors) == 1
    assert "Invalid session ID" in errors[0][1]


def test_send_message_to_agent(qapp, mock_claude_dir: Path):
    """Verify send_message_to_agent writes to the agent's inbox file."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    bridge.send_message_to_agent("test-team", "coder", "Hello from bridge test")

    # Verify the inbox file was updated
    inbox_path = mock_claude_dir / "teams" / "test-team" / "inboxes" / "coder.json"
    messages = json.loads(inbox_path.read_text())

    # Should have the original message plus the new one
    assert len(messages) == 2
    new_msg = messages[1]
    assert new_msg["from"] == "swarmdash"
    assert new_msg["text"] == "Hello from bridge test"
    assert new_msg["read"] is False


def test_send_message_to_new_agent(qapp, mock_claude_dir: Path):
    """Verify send_message_to_agent creates inbox for agent with no existing inbox."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    bridge.send_message_to_agent("test-team", "lead", "Hello lead")

    inbox_path = mock_claude_dir / "teams" / "test-team" / "inboxes" / "lead.json"
    assert inbox_path.exists()
    messages = json.loads(inbox_path.read_text())
    assert len(messages) == 1
    assert messages[0]["from"] == "swarmdash"
    assert messages[0]["text"] == "Hello lead"


def test_create_task_increments_id(qapp, mock_claude_dir: Path):
    """Verify sequential task creation increments IDs correctly."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    bridge.create_task("test-team", "First new task")
    bridge.create_task("test-team", "Second new task")

    task2 = mock_claude_dir / "tasks" / "test-team" / "2.json"
    task3 = mock_claude_dir / "tasks" / "test-team" / "3.json"
    assert task2.exists()
    assert task3.exists()
    assert json.loads(task2.read_text())["subject"] == "First new task"
    assert json.loads(task3.read_text())["subject"] == "Second new task"


def test_send_prompt_accepts_valid_uuid(qapp, mock_claude_dir: Path):
    """Verify send_prompt does NOT emit error for a valid UUID session ID."""
    with patch("swarmdash.watcher.SwarmWatcher.discover_sessions", return_value=[]):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

    errors = []
    bridge.prompt_error.connect(lambda sid, msg: errors.append((sid, msg)))

    # Patch the worker so it doesn't actually spawn a subprocess
    with patch("swarmdash.qt.data_bridge.PromptWorker.start"):
        bridge.send_prompt("12345678-1234-5678-1234-567812345678", "Hello")

    # No error should have been emitted
    assert len(errors) == 0
