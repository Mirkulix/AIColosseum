"""Tests for session discovery."""

import json
from pathlib import Path
from unittest.mock import patch

from swarmdash.models import SessionStatus
from swarmdash.watcher import SwarmWatcher


def _create_session_fixtures(tmp_path: Path, session_id: str = "abc-123") -> None:
    """Create mock Claude directory structure with session data."""
    # Debug log (recent)
    debug_dir = tmp_path / "debug"
    debug_dir.mkdir()
    debug_file = debug_dir / f"{session_id}.txt"
    debug_file.write_text("2026-02-18T10:00:00Z [DEBUG] test log\n")

    # Project dir with JSONL
    project_dir = tmp_path / "projects" / "-home-user-myproject"
    project_dir.mkdir(parents=True)
    jsonl_data = {
        "type": "user",
        "message": {"content": "Hello, help me fix this bug"},
        "sessionId": session_id,
        "cwd": "/home/user/myproject",
    }
    (project_dir / f"{session_id}.jsonl").write_text(json.dumps(jsonl_data) + "\n")

    # Teams dir with team config linking to this session
    teams_dir = tmp_path / "teams" / "my-team"
    teams_dir.mkdir(parents=True)
    config = {
        "name": "my-team",
        "description": "Test team",
        "createdAt": 1000000,
        "leadAgentId": "lead@my-team",
        "leadSessionId": session_id,
        "members": [
            {
                "agentId": "lead@my-team",
                "name": "lead",
                "agentType": "team-lead",
                "joinedAt": 1000000,
            }
        ],
    }
    (teams_dir / "config.json").write_text(json.dumps(config))

    # Tasks dir
    (tmp_path / "tasks").mkdir()


def test_match_process_to_session(tmp_path: Path):
    """Test matching a process to its session via filesystem."""
    session_id = "test-session-001"
    _create_session_fixtures(tmp_path, session_id)

    watcher = SwarmWatcher(tmp_path)
    proc = {
        "pid": 12345,
        "uptime_seconds": 600,
        "cpu_percent": 5.0,
        "memory_mb": 200.0,
        "started_at": "Mi Feb 18 12:00:00 2026",
        "cwd": "/home/user/myproject",
    }

    session = watcher._match_process_to_session(proc)
    assert session is not None
    assert session.pid == 12345
    assert session.session_id == session_id
    assert session.first_prompt == "Hello, help me fix this bug"
    assert session.team_name == "my-team"
    assert session.cpu_percent == 5.0


def test_match_process_no_session(tmp_path: Path):
    """Test process with no matching session files."""
    (tmp_path / "debug").mkdir()
    (tmp_path / "projects").mkdir()
    (tmp_path / "teams").mkdir()
    (tmp_path / "tasks").mkdir()

    watcher = SwarmWatcher(tmp_path)
    proc = {
        "pid": 99999,
        "uptime_seconds": 10,
        "cpu_percent": 1.0,
        "memory_mb": 100.0,
        "started_at": "Mi Feb 18 12:00:00 2026",
        "cwd": "/some/unknown/path",
    }

    session = watcher._match_process_to_session(proc)
    assert session is not None
    assert session.session_id.startswith("pid-")  # Fallback ID


def test_session_status_active(tmp_path: Path):
    """Test that recently modified debug log means active status."""
    session_id = "active-session"
    _create_session_fixtures(tmp_path, session_id)

    watcher = SwarmWatcher(tmp_path)
    proc = {
        "pid": 100,
        "uptime_seconds": 60,
        "cpu_percent": 3.0,
        "memory_mb": 150.0,
        "started_at": "Mi Feb 18 12:00:00 2026",
        "cwd": "/home/user/myproject",
    }
    session = watcher._match_process_to_session(proc)
    assert session.status == SessionStatus.active


def test_discover_sessions_with_mock_processes(tmp_path: Path):
    """Test discover_sessions with mocked process list."""
    session_id = "discover-test"
    _create_session_fixtures(tmp_path, session_id)

    watcher = SwarmWatcher(tmp_path)
    mock_procs = [
        {
            "pid": 42,
            "uptime_seconds": 300,
            "cpu_percent": 2.5,
            "memory_mb": 250.0,
            "started_at": "Mi Feb 18 12:00:00 2026",
            "cwd": "/home/user/myproject",
        }
    ]

    with patch.object(watcher, "_get_claude_processes", return_value=mock_procs):
        sessions = watcher.discover_sessions()

    assert len(sessions) == 1
    assert sessions[0].pid == 42
    assert sessions[0].session_id == session_id
