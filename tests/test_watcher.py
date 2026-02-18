"""Tests for the file system watcher."""

import json
from pathlib import Path

import pytest

from swarmdash.models import AgentStatus
from swarmdash.watcher import SwarmWatcher


@pytest.fixture
def mock_claude_dir(tmp_path: Path) -> Path:
    """Create a mock ~/.claude directory structure."""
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

    # Write tasks
    task1 = {
        "id": "1",
        "subject": "Plan architecture",
        "status": "completed",
        "owner": "lead",
        "blocks": ["2"],
        "blockedBy": [],
    }
    task2 = {
        "id": "2",
        "subject": "Write code",
        "activeForm": "Writing code",
        "status": "in_progress",
        "owner": "coder",
        "blocks": [],
        "blockedBy": ["1"],
    }
    (tasks_dir / "1.json").write_text(json.dumps(task1))
    (tasks_dir / "2.json").write_text(json.dumps(task2))

    # Write inbox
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


def test_discover_teams(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    teams = watcher.discover_teams()
    assert "test-team" in teams


def test_load_team(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    team = watcher.load_team("test-team")
    assert team is not None
    assert team.name == "test-team"
    assert len(team.members) == 2


def test_load_tasks(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    tasks = watcher.load_tasks("test-team")
    assert len(tasks) == 2
    assert tasks[0].subject == "Plan architecture"
    assert tasks[1].status.value == "in_progress"


def test_load_inbox(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    msgs = watcher.load_inbox("test-team", "coder")
    assert len(msgs) == 1
    assert msgs[0].from_agent == "lead"


def test_enrich_agents(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    team = watcher.load_team("test-team")
    tasks = watcher.load_tasks("test-team")
    watcher.enrich_agents_with_tasks(team, tasks)

    lead = team.get_agent("lead")
    coder = team.get_agent("coder")
    assert lead.status == AgentStatus.completed
    assert coder.status == AgentStatus.running
    assert coder.current_task == "Write code"


def test_no_team(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    assert watcher.load_team("nonexistent") is None
    assert watcher.load_tasks("nonexistent") == []


def test_create_task(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)

    # Create first task (team already has tasks 1 and 2)
    task = watcher.create_task("test-team", "New task", "A description", "coder")
    assert task.id == "3"
    assert task.subject == "New task"
    assert task.description == "A description"
    assert task.owner == "coder"
    assert task.status.value == "pending"

    # Verify file was written
    task_file = mock_claude_dir / "tasks" / "test-team" / "3.json"
    assert task_file.exists()
    data = json.loads(task_file.read_text())
    assert data["subject"] == "New task"

    # Verify highwatermark
    hwm = mock_claude_dir / "tasks" / "test-team" / ".highwatermark"
    assert hwm.read_text() == "3"

    # Create another task and verify ID increments
    task2 = watcher.create_task("test-team", "Second new task")
    assert task2.id == "4"


def test_send_inbox_message(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)

    # Append to existing inbox
    watcher.send_inbox_message("test-team", "coder", "swarmdash", "Hello coder")

    msgs = watcher.load_inbox("test-team", "coder")
    assert len(msgs) == 2
    assert msgs[1].from_agent == "swarmdash"
    assert msgs[1].text == "Hello coder"
    assert msgs[1].read is False

    # Send to a new agent (no existing inbox)
    watcher.send_inbox_message("test-team", "lead", "swarmdash", "Hello lead")
    msgs = watcher.load_inbox("test-team", "lead")
    assert len(msgs) == 1
    assert msgs[0].text == "Hello lead"


def test_send_prompt_to_session(mock_claude_dir: Path):
    from unittest.mock import MagicMock, patch

    watcher = SwarmWatcher(mock_claude_dir)

    with patch("subprocess.Popen") as mock_popen:
        mock_proc = MagicMock()
        mock_popen.return_value = mock_proc

        proc = watcher.send_prompt_to_session("abc-123", "What is 2+2?", "/tmp")

        mock_popen.assert_called_once()
        call_args = mock_popen.call_args
        cmd = call_args[0][0]
        assert "claude" == cmd[0]
        assert "--resume" in cmd
        assert "abc-123" in cmd
        assert "What is 2+2?" in cmd
        assert "--output-format" in cmd
        assert "stream-json" in cmd
        assert call_args[1]["cwd"] == "/tmp"
        assert proc is mock_proc
