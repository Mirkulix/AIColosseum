"""Tests for agent messaging, unread badges, and team info."""

import json

import pytest
from PySide6.QtWidgets import QApplication

from swarmdash.models import Agent, InboxMessage, Team
from swarmdash.qt.data_bridge import SwarmDataBridge


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def mock_claude_dir(tmp_path):
    """Create mock Claude directory with team, tasks, and inbox."""
    teams_dir = tmp_path / "teams" / "msg-team"
    teams_dir.mkdir(parents=True)
    config = {
        "name": "msg-team",
        "description": "Messaging test team",
        "createdAt": 1700000000000,
        "leadAgentId": "lead-001",
        "members": [
            {
                "agentId": "lead-001",
                "name": "lead",
                "agentType": "general-purpose",
                "color": "blue",
            },
            {
                "agentId": "dev-001",
                "name": "developer",
                "agentType": "general-purpose",
                "color": "green",
            },
        ],
    }
    (teams_dir / "config.json").write_text(json.dumps(config))

    tasks_dir = tmp_path / "tasks" / "msg-team"
    tasks_dir.mkdir(parents=True)
    task = {
        "id": "1",
        "subject": "Test task",
        "status": "pending",
        "owner": "developer",
        "blocks": [],
        "blockedBy": [],
    }
    (tasks_dir / "1.json").write_text(json.dumps(task))

    inboxes_dir = teams_dir / "inboxes"
    inboxes_dir.mkdir()
    inbox = [
        {
            "from": "lead",
            "text": "Start working",
            "timestamp": "2025-01-01T10:00:00Z",
            "color": "blue",
            "read": False,
        },
        {
            "from": "lead",
            "text": "Any updates?",
            "timestamp": "2025-01-01T11:00:00Z",
            "color": "blue",
            "read": True,
        },
    ]
    (inboxes_dir / "developer.json").write_text(json.dumps(inbox))
    return tmp_path


class TestAgentDetailMessageSignal:
    """Test that AgentDetailPanel emits message_send_requested correctly."""

    def test_message_signal_emitted(self, qapp):
        from swarmdash.qt.widgets.agent_detail import AgentDetailPanel

        panel = AgentDetailPanel()
        agent = Agent(
            agentId="test-001",
            name="test-agent",
            agentType="general-purpose",
        )
        panel.set_agent(agent, [], [])

        received = []
        panel.message_send_requested.connect(lambda name, text: received.append((name, text)))

        # Simulate typing and clicking send
        panel._msg_input.setPlainText("Hello agent!")
        panel._on_send_message()

        assert len(received) == 1
        assert received[0] == ("test-agent", "Hello agent!")
        # Input should be cleared after send
        assert panel._msg_input.toPlainText() == ""

    def test_empty_message_not_sent(self, qapp):
        from swarmdash.qt.widgets.agent_detail import AgentDetailPanel

        panel = AgentDetailPanel()
        agent = Agent(agentId="t-001", name="test", agentType="gp")
        panel.set_agent(agent, [], [])

        received = []
        panel.message_send_requested.connect(lambda name, text: received.append((name, text)))

        panel._msg_input.setPlainText("   ")
        panel._on_send_message()

        assert len(received) == 0


class TestUnreadBadgeCount:
    """Test unread badge calculation on agent cards."""

    def test_unread_badge_set(self, qapp):
        from swarmdash.qt.widgets.team_panel import AgentCard

        agent = Agent(agentId="a-001", name="agent", agentType="gp", color="blue")
        card = AgentCard(agent, [])

        # Widget not shown on screen, so use isHidden() which checks the widget's own flag
        assert card._unread_badge.isHidden()

        card.set_unread_count(3)
        assert not card._unread_badge.isHidden()
        assert card._unread_badge.text() == "3"

        card.set_unread_count(0)
        assert card._unread_badge.isHidden()

    def test_team_panel_sets_badges(self, qapp):
        from swarmdash.qt.widgets.team_panel import TeamPanel

        panel = TeamPanel()
        team = Team(
            name="test",
            members=[
                Agent(agentId="a1", name="alice", agentType="gp", color="blue"),
                Agent(agentId="a2", name="bob", agentType="gp", color="green"),
            ],
        )
        messages = {
            "alice": [
                InboxMessage(from_agent="bob", text="hi", read=False),
                InboxMessage(from_agent="bob", text="hello", read=False),
            ],
            "bob": [
                InboxMessage(from_agent="alice", text="hey", read=True),
            ],
        }
        panel.set_team(team, [], messages)

        # Alice should have 2 unread
        alice_card = panel._cards_by_name.get("alice")
        assert alice_card is not None
        assert not alice_card._unread_badge.isHidden()
        assert alice_card._unread_badge.text() == "2"

        # Bob should have 0 unread (all read)
        bob_card = panel._cards_by_name.get("bob")
        assert bob_card is not None
        assert bob_card._unread_badge.isHidden()


class TestTeamInfoDisplay:
    """Test team metadata display in TeamView."""

    def test_team_metadata_shown(self, qapp):
        from swarmdash.qt.widgets.team_view import TeamView

        view = TeamView()
        view.set_callbacks(
            get_agent_tasks=lambda name: [],
            get_agent_messages=lambda name: [],
        )

        team = Team(
            name="meta-team",
            description="A team for testing metadata",
            createdAt=1700000000000,
            leadAgentId="lead-001",
            members=[
                Agent(agentId="lead-001", name="lead", agentType="gp"),
            ],
        )
        view.set_team(team, [])

        # Use isHidden() since widget's parent isn't shown on screen
        assert not view._team_meta_widget.isHidden()
        assert "testing metadata" in view._team_description.text()
        assert "lead" in view._team_lead_label.text().lower()

    def test_no_metadata_hidden(self, qapp):
        from swarmdash.qt.widgets.team_view import TeamView

        view = TeamView()
        view.set_callbacks(
            get_agent_tasks=lambda name: [],
            get_agent_messages=lambda name: [],
        )

        team = Team(
            name="plain-team",
            members=[Agent(agentId="a1", name="agent", agentType="gp")],
        )
        view.set_team(team, [])

        assert view._team_meta_widget.isHidden()


class TestMessageSendFlow:
    """Test the full message send flow through the data bridge."""

    def test_send_message_signal_chain(self, qapp, mock_claude_dir):
        bridge = SwarmDataBridge(claude_dir=mock_claude_dir, team_name="msg-team")
        bridge._state.watcher.discover_sessions = lambda: []

        signals_received = []
        bridge.message_sent.connect(
            lambda team, agent: signals_received.append((team, agent))
        )

        bridge.send_message_to_agent("msg-team", "developer", "Test message")

        assert len(signals_received) == 1
        assert signals_received[0] == ("msg-team", "developer")

        # Verify message was written to file
        inbox_path = mock_claude_dir / "teams" / "msg-team" / "inboxes" / "developer.json"
        messages = json.loads(inbox_path.read_text())
        assert len(messages) == 3  # 2 original + 1 new
        assert messages[-1]["text"] == "Test message"
        assert messages[-1]["from"] == "swarmdash"
