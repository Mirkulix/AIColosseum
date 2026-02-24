"""Reactive state store for SwarmDash."""

from __future__ import annotations

import logging

from swarmdash.models import Agent, InboxMessage, Session, Task, Team
from swarmdash.watcher import SwarmWatcher

logger = logging.getLogger(__name__)


class SwarmState:
    """Holds the current state of the observed swarm and provides refresh logic."""

    def __init__(self, watcher: SwarmWatcher, team_name: str | None = None):
        self.watcher = watcher
        self._team_name = team_name
        self.team: Team | None = None
        self.tasks: list[Task] = []
        self.messages: dict[str, list[InboxMessage]] = {}  # agent_name -> messages
        self.sessions: list[Session] = []

    @property
    def team_name(self) -> str | None:
        return self._team_name

    @team_name.setter
    def team_name(self, value: str | None) -> None:
        self._team_name = value
        self.refresh()

    @property
    def agents(self) -> list[Agent]:
        return self.team.members if self.team else []

    @property
    def active_tasks(self) -> list[Task]:
        return [t for t in self.tasks if t.status.value != "deleted"]

    def discover_team(self) -> str | None:
        """Auto-discover the first available team."""
        session_teams = [s.team_name for s in self.sessions if s.team_name]
        teams = self.watcher.discover_teams(session_teams=session_teams)
        if teams:
            return teams[0]
        return None

    def refresh(self) -> None:
        """Reload all state from disk."""
        # Always refresh sessions
        self.sessions = self.watcher.discover_sessions()

        if not self._team_name:
            self._team_name = self.discover_team()
        if not self._team_name:
            self.team = None
            self.tasks = []
            self.messages = {}
            return

        self.team = self.watcher.load_team(self._team_name, sessions=self.sessions)
        self.tasks = self.watcher.load_tasks(self._team_name)

        if self.team:
            self.watcher.enrich_agents_with_tasks(self.team, self.tasks)
            # Load inbox messages for each agent
            self.messages = {}
            for agent in self.team.members:
                msgs = self.watcher.load_inbox(self._team_name, agent.name)
                if msgs:
                    self.messages[agent.name] = msgs

    def get_agent_tasks(self, agent_name: str) -> list[Task]:
        """Get all tasks owned by a specific agent."""
        return [t for t in self.active_tasks if t.owner == agent_name]

    def get_agent_messages(self, agent_name: str) -> list[InboxMessage]:
        """Get inbox messages for an agent."""
        return self.messages.get(agent_name, [])

    def get_session_by_id(self, session_id: str) -> Session | None:
        for s in self.sessions:
            if s.session_id == session_id:
                return s
        return None

    def summary(self) -> dict:
        """Return a summary dict for the status bar."""
        active_sessions = sum(1 for s in self.sessions if s.status.value == "active")
        if not self.team:
            return {
                "team": "none",
                "agents": 0,
                "running": 0,
                "tasks": 0,
                "sessions": len(self.sessions),
                "active_sessions": active_sessions,
            }
        running = sum(1 for a in self.agents if a.status.value == "running")
        return {
            "team": self.team.name,
            "agents": self.team.agent_count,
            "running": running,
            "tasks": len(self.active_tasks),
            "sessions": len(self.sessions),
            "active_sessions": active_sessions,
        }
