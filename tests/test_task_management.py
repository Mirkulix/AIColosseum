"""Tests for task management: update_task, delete_task, and TaskCreateDialog."""

import json
from pathlib import Path

import pytest

from swarmdash.watcher import SwarmWatcher


@pytest.fixture
def mock_claude_dir(tmp_path: Path) -> Path:
    """Create a mock ~/.claude directory with a team and tasks."""
    teams_dir = tmp_path / "teams" / "test-team"
    teams_dir.mkdir(parents=True)
    tasks_dir = tmp_path / "tasks" / "test-team"
    tasks_dir.mkdir(parents=True)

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
        "description": "Design the system",
        "status": "completed",
        "owner": "lead",
        "blocks": ["2"],
        "blockedBy": [],
    }
    task2 = {
        "id": "2",
        "subject": "Write code",
        "description": "Implement features",
        "activeForm": "Writing code",
        "status": "in_progress",
        "owner": "coder",
        "blocks": [],
        "blockedBy": ["1"],
    }
    (tasks_dir / "1.json").write_text(json.dumps(task1))
    (tasks_dir / "2.json").write_text(json.dumps(task2))

    return tmp_path


def test_update_task_subject(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    task = watcher.update_task("test-team", "1", subject="Updated plan")
    assert task is not None
    assert task.subject == "Updated plan"
    # Verify written to disk
    data = json.loads((mock_claude_dir / "tasks" / "test-team" / "1.json").read_text())
    assert data["subject"] == "Updated plan"


def test_update_task_status(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    task = watcher.update_task("test-team", "2", status="completed")
    assert task is not None
    assert task.status.value == "completed"
    data = json.loads((mock_claude_dir / "tasks" / "test-team" / "2.json").read_text())
    assert data["status"] == "completed"


def test_update_task_owner(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    task = watcher.update_task("test-team", "2", owner="lead")
    assert task is not None
    assert task.owner == "lead"
    data = json.loads((mock_claude_dir / "tasks" / "test-team" / "2.json").read_text())
    assert data["owner"] == "lead"


def test_update_task_multiple_fields(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    task = watcher.update_task(
        "test-team", "1", subject="New subject", description="New desc", owner="coder"
    )
    assert task is not None
    assert task.subject == "New subject"
    assert task.description == "New desc"
    assert task.owner == "coder"


def test_update_task_preserves_other_fields(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    task = watcher.update_task("test-team", "2", subject="Changed subject")
    assert task is not None
    assert task.subject == "Changed subject"
    # Other fields should remain unchanged
    assert task.owner == "coder"
    assert task.status.value == "in_progress"
    assert task.blocked_by == ["1"]


def test_update_task_nonexistent(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    result = watcher.update_task("test-team", "999", subject="Nope")
    assert result is None


def test_update_task_nonexistent_team(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    result = watcher.update_task("no-team", "1", subject="Nope")
    assert result is None


def test_delete_task(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    success = watcher.delete_task("test-team", "1")
    assert success is True
    # Verify status is deleted on disk
    data = json.loads((mock_claude_dir / "tasks" / "test-team" / "1.json").read_text())
    assert data["status"] == "deleted"


def test_delete_task_nonexistent(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    success = watcher.delete_task("test-team", "999")
    assert success is False


def test_delete_task_preserves_other_fields(mock_claude_dir: Path):
    watcher = SwarmWatcher(mock_claude_dir)
    watcher.delete_task("test-team", "2")
    data = json.loads((mock_claude_dir / "tasks" / "test-team" / "2.json").read_text())
    assert data["status"] == "deleted"
    assert data["subject"] == "Write code"
    assert data["owner"] == "coder"
