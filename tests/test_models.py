"""Tests for data models."""

from swarmdash.models import Agent, AgentStatus, InboxMessage, Task, TaskStatus, Team

SAMPLE_CONFIG = {
    "name": "test-team",
    "description": "Test team",
    "createdAt": 1771411184290,
    "leadAgentId": "team-lead@test-team",
    "members": [
        {
            "agentId": "lead@test-team",
            "name": "team-lead",
            "agentType": "team-lead",
            "model": "claude-opus-4-6",
            "color": "red",
            "joinedAt": 1771411184290,
            "cwd": "/tmp/test",
        },
        {
            "agentId": "worker@test-team",
            "name": "worker",
            "agentType": "general-purpose",
            "model": "claude-sonnet-4-6",
            "color": "blue",
            "joinedAt": 1771411200000,
            "cwd": "/tmp/test",
            "backendType": "in-process",
        },
    ],
}

SAMPLE_TASK = {
    "id": "1",
    "subject": "Do something",
    "description": "Detailed description",
    "activeForm": "Doing something",
    "status": "in_progress",
    "blocks": ["2"],
    "blockedBy": [],
    "owner": "worker",
}


def test_team_parsing():
    team = Team.model_validate(SAMPLE_CONFIG)
    assert team.name == "test-team"
    assert team.agent_count == 2
    assert team.members[0].name == "team-lead"
    assert team.members[1].agent_type == "general-purpose"


def test_team_get_agent():
    team = Team.model_validate(SAMPLE_CONFIG)
    agent = team.get_agent("worker")
    assert agent is not None
    assert agent.model == "claude-sonnet-4-6"
    assert team.get_agent("nonexistent") is None


def test_task_parsing():
    task = Task.model_validate(SAMPLE_TASK)
    assert task.id == "1"
    assert task.subject == "Do something"
    assert task.status == TaskStatus.in_progress
    assert task.owner == "worker"
    assert task.blocks == ["2"]
    assert not task.is_internal


def test_task_internal():
    data = {**SAMPLE_TASK, "metadata": {"_internal": True}}
    task = Task.model_validate(data)
    assert task.is_internal


def test_agent_default_status():
    agent = Agent.model_validate(SAMPLE_CONFIG["members"][0])
    assert agent.status == AgentStatus.unknown


def test_inbox_message():
    msg = InboxMessage.model_validate(
        {
            "from": "worker",
            "text": '{"type": "task_completed"}',
            "timestamp": "2026-02-18T10:00:00Z",
            "color": "blue",
            "read": False,
        }
    )
    assert msg.from_agent == "worker"
    assert not msg.read
