"""Integration tests: end-to-end flows through watcher and data bridge."""

import json

import pytest
from PySide6.QtWidgets import QApplication

from swarmdash.qt.data_bridge import SwarmDataBridge
from swarmdash.watcher import SwarmWatcher


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def mock_claude_dir(tmp_path):
    """Create a complete mock Claude directory structure."""
    teams_dir = tmp_path / "teams" / "test-team"
    teams_dir.mkdir(parents=True)

    config = {
        "name": "test-team",
        "description": "Integration test team",
        "createdAt": 1700000000000,
        "leadAgentId": "lead-001",
        "leadSessionId": "abc-123",
        "members": [
            {
                "agentId": "lead-001",
                "name": "team-lead",
                "agentType": "general-purpose",
                "model": "claude-sonnet-4-6",
                "color": "blue",
                "joinedAt": 1700000000000,
            },
            {
                "agentId": "worker-001",
                "name": "worker",
                "agentType": "general-purpose",
                "model": "claude-haiku-4-5",
                "color": "green",
                "joinedAt": 1700000001000,
            },
        ],
    }
    (teams_dir / "config.json").write_text(json.dumps(config))

    tasks_dir = tmp_path / "tasks" / "test-team"
    tasks_dir.mkdir(parents=True)

    task1 = {
        "id": "1",
        "subject": "Build feature A",
        "description": "Implement feature A",
        "status": "in_progress",
        "owner": "worker",
        "blocks": [],
        "blockedBy": [],
    }
    (tasks_dir / "1.json").write_text(json.dumps(task1))
    (tasks_dir / ".highwatermark").write_text("1")

    inboxes_dir = teams_dir / "inboxes"
    inboxes_dir.mkdir()
    inbox = [
        {
            "from": "team-lead",
            "text": "Please start on feature A",
            "timestamp": "2025-01-01T10:00:00Z",
            "color": "blue",
            "read": False,
        }
    ]
    (inboxes_dir / "worker.json").write_text(json.dumps(inbox))

    return tmp_path


class TestEndToEndTaskLifecycle:
    """Create → update → delete a task through the full stack."""

    def test_create_update_delete(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

        # Create
        bridge.create_task("test-team", "New task", "Description here", "worker")
        task_file = mock_claude_dir / "tasks" / "test-team" / "2.json"
        assert task_file.exists()
        data = json.loads(task_file.read_text())
        assert data["subject"] == "New task"
        assert data["description"] == "Description here"
        assert data["owner"] == "worker"
        assert data["status"] == "pending"

        # Update status
        bridge.update_task("test-team", "2", status="in_progress")
        data = json.loads(task_file.read_text())
        assert data["status"] == "in_progress"

        # Reassign
        bridge.update_task("test-team", "2", owner="team-lead")
        data = json.loads(task_file.read_text())
        assert data["owner"] == "team-lead"
        assert data["subject"] == "New task"  # preserved

        # Delete
        bridge.delete_task("test-team", "2")
        data = json.loads(task_file.read_text())
        assert data["status"] == "deleted"

    def test_create_multiple_tasks_sequential_ids(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

        bridge.create_task("test-team", "Task A", "", "")
        bridge.create_task("test-team", "Task B", "", "")

        hwm = (mock_claude_dir / "tasks" / "test-team" / ".highwatermark").read_text()
        # After task 1 already exists and we create 2 more, hwm should be 3
        assert int(hwm) == 3


class TestEndToEndMessaging:
    """Send messages and verify inbox updates."""

    def test_send_message_appends_to_inbox(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

        bridge.send_message_to_agent("test-team", "worker", "Hello from SwarmDash!")

        inbox_path = mock_claude_dir / "teams" / "test-team" / "inboxes" / "worker.json"
        messages = json.loads(inbox_path.read_text())
        assert len(messages) == 2  # 1 original + 1 new
        assert messages[-1]["from"] == "swarmdash"
        assert messages[-1]["text"] == "Hello from SwarmDash!"
        assert messages[-1]["read"] is False

    def test_send_message_to_new_agent(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")

        bridge.send_message_to_agent("test-team", "team-lead", "Hey lead!")

        inbox_path = mock_claude_dir / "teams" / "test-team" / "inboxes" / "team-lead.json"
        assert inbox_path.exists()
        messages = json.loads(inbox_path.read_text())
        assert len(messages) == 1
        assert messages[0]["text"] == "Hey lead!"


class TestEndToEndRefresh:
    """Full state refresh cycle."""

    def test_refresh_loads_all_data(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")
        # Patch discover_sessions to avoid calling ps
        bridge._state.watcher.discover_sessions = lambda: []

        signals_received = {"team": False, "sessions": False, "status": False}

        def on_team(team, tasks):
            signals_received["team"] = True
            assert team is not None
            assert team.name == "test-team"
            assert len(team.members) == 2
            assert len(tasks) >= 1

        def on_sessions(sessions):
            signals_received["sessions"] = True

        def on_status(summary):
            signals_received["status"] = True
            assert summary["team"] == "test-team"

        bridge.team_updated.connect(on_team)
        bridge.sessions_updated.connect(on_sessions)
        bridge.status_updated.connect(on_status)

        bridge.force_refresh()

        assert signals_received["team"]
        assert signals_received["sessions"]
        assert signals_received["status"]

    def test_agent_enrichment_after_refresh(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="test-team")
        bridge._state.watcher.discover_sessions = lambda: []

        bridge.force_refresh()

        team = bridge._state.team
        assert team is not None
        worker = team.get_agent("worker")
        assert worker is not None
        assert worker.status.value == "running"  # has in_progress task


class TestJsonlRoundTrip:
    """Write JSONL lines → parse → verify ActivityEvents."""

    def test_write_and_parse_jsonl(self, tmp_path):
        from swarmdash.parsers.jsonl_parser import JsonlParser

        jsonl_path = tmp_path / "session.jsonl"
        events_data = [
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {"type": "tool_use", "name": "Read", "input": {"file_path": "/a.py"}}
                    ]
                },
            },
            {
                "type": "assistant",
                "message": {"content": [{"type": "text", "text": "Analysis complete."}]},
            },
            {"type": "system", "message": {"durationMs": 2500}},
            {
                "type": "assistant",
                "message": {
                    "content": [],
                    "usage": {"input_tokens": 500, "output_tokens": 100},
                },
            },
        ]

        with open(jsonl_path, "w") as f:
            for event in events_data:
                f.write(json.dumps(event) + "\n")

        parsed = []
        with open(jsonl_path) as f:
            for line in f:
                data = json.loads(line.strip())
                event = JsonlParser.parse_line(data)
                if event:
                    parsed.append(event)

        assert len(parsed) == 4
        assert parsed[0].event_type == "tool_call"
        assert parsed[1].event_type == "text"
        assert parsed[2].event_type == "turn_complete"
        assert parsed[3].event_type == "token_usage"


class TestFindSessionJsonl:
    """Test watcher.find_session_jsonl()."""

    def test_find_by_exact_match(self, tmp_path):
        watcher = SwarmWatcher(claude_dir=tmp_path)
        projects_dir = tmp_path / "projects" / "-home-user-project"
        projects_dir.mkdir(parents=True)
        jsonl = projects_dir / "abc-123.jsonl"
        jsonl.write_text('{"type":"user"}\n')

        result = watcher.find_session_jsonl("abc-123", "home-user-project")
        assert result is not None
        assert result.name == "abc-123.jsonl"

    def test_find_via_sessions_index(self, tmp_path):
        watcher = SwarmWatcher(claude_dir=tmp_path)
        projects_dir = tmp_path / "projects" / "-some-other-path"
        projects_dir.mkdir(parents=True)

        index = {
            "entries": [
                {"sessionId": "sess-456", "projectPath": "/home/user/project"}
            ]
        }
        (projects_dir / "sessions-index.json").write_text(json.dumps(index))
        jsonl = projects_dir / "sess-456.jsonl"
        jsonl.write_text('{"type":"user"}\n')

        result = watcher.find_session_jsonl("sess-456", "home-user-project")
        assert result is not None
        assert result.name == "sess-456.jsonl"

    def test_find_returns_none_when_missing(self, tmp_path):
        watcher = SwarmWatcher(claude_dir=tmp_path)
        (tmp_path / "projects").mkdir()

        result = watcher.find_session_jsonl("nonexistent", "home-user-project")
        assert result is None
