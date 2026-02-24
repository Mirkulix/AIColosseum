"""Data models matching Claude Code's file structures."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    """Derived agent status based on task ownership and task states."""

    idle = "idle"
    running = "running"
    completed = "completed"
    unknown = "unknown"


class TaskStatus(str, Enum):
    """Task status as stored in Claude Code task JSON files."""

    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"
    deleted = "deleted"


class Agent(BaseModel):
    """An agent in a Claude Code team. Parsed from config.json members array."""

    agent_id: str = Field(alias="agentId")
    name: str
    agent_type: str = Field(alias="agentType")
    model: str = ""
    color: str = ""
    joined_at: int = Field(default=0, alias="joinedAt")
    cwd: str = ""
    backend_type: str = Field(default="", alias="backendType")

    # Derived fields (not from JSON)
    status: AgentStatus = AgentStatus.unknown
    current_task: str = ""

    model_config = {"populate_by_name": True}


class Task(BaseModel):
    """A task in a Claude Code team. Parsed from task JSON files."""

    id: str
    subject: str
    description: str = ""
    active_form: str = Field(default="", alias="activeForm")
    status: TaskStatus = TaskStatus.pending
    blocks: list[str] = Field(default_factory=list)
    blocked_by: list[str] = Field(default_factory=list, alias="blockedBy")
    owner: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}

    @property
    def is_internal(self) -> bool:
        return self.metadata.get("_internal", False)


class InboxMessage(BaseModel):
    """A message in an agent's inbox."""

    from_agent: str = Field(alias="from")
    text: str
    timestamp: str = ""
    color: str = ""
    read: bool = False

    model_config = {"populate_by_name": True}


class SessionStatus(str, Enum):
    """Whether a Claude Code session is currently running."""

    active = "active"
    idle = "idle"
    dead = "dead"


class Session(BaseModel):
    """A running Claude Code session discovered from the filesystem + process list."""

    session_id: str
    pid: int = 0
    project_path: str = ""
    project_dir_name: str = ""  # The ~/.claude/projects/ subdirectory name
    cwd: str = ""
    status: SessionStatus = SessionStatus.active
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    started_at: str = ""
    uptime_seconds: int = 0
    debug_log_size: int = 0
    last_activity_seconds: int = 0  # Seconds since last debug log write
    first_prompt: str = ""
    team_name: str = ""  # Non-empty if session has an active team
    model: str = ""


class Team(BaseModel):
    """A Claude Code team. Parsed from teams/{name}/config.json."""

    name: str
    description: str = ""
    created_at: int = Field(default=0, alias="createdAt")
    lead_agent_id: str = Field(default="", alias="leadAgentId")
    lead_session_id: str = Field(default="", alias="leadSessionId")
    members: list[Agent] = Field(default_factory=list)

    model_config = {"populate_by_name": True}

    @property
    def agent_count(self) -> int:
        return len(self.members)

    def get_agent(self, name: str) -> Agent | None:
        for agent in self.members:
            if agent.name == name:
                return agent
        return None


class TokenUsage(BaseModel):
    """Token usage counters from Claude API responses."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0


class ActivityEvent(BaseModel):
    """A single parsed event from a session JSONL file."""

    timestamp: datetime | None = None
    event_type: str  # "tool_call", "text", "progress", "turn_complete", "token_usage"
    summary: str  # Human-readable one-liner
    details: dict[str, Any] = Field(default_factory=dict)
    session_id: str = ""
