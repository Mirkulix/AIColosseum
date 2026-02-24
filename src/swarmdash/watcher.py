"""File system watcher for Claude Code team/task directories."""

from __future__ import annotations

import asyncio
import json
import logging
import subprocess
import time
from pathlib import Path
from typing import Callable

from watchfiles import awatch

from swarmdash.models import (
    AgentStatus,
    InboxMessage,
    Session,
    SessionStatus,
    Task,
    TaskStatus,
    Team,
)

logger = logging.getLogger(__name__)

DEFAULT_CLAUDE_DIR = Path.home() / ".claude"


class SwarmWatcher:
    """Watches ~/.claude/ directories for team and task changes."""

    def __init__(self, claude_dir: Path = DEFAULT_CLAUDE_DIR):
        self.claude_dir = claude_dir
        self.teams_dir = claude_dir / "teams"
        self.tasks_dir = claude_dir / "tasks"
        self.projects_dir = claude_dir / "projects"
        self.debug_dir = claude_dir / "debug"
        self._callbacks: list[Callable] = []
        self._stop_event = asyncio.Event()

    def on_change(self, callback: Callable) -> None:
        """Register a callback for state changes."""
        self._callbacks.append(callback)

    def _notify(self, event_type: str, data: dict) -> None:
        for cb in self._callbacks:
            cb(event_type, data)

    def discover_teams(self, session_teams: list[str] | None = None) -> list[str]:
        """Find all team names from config dirs, task dirs, and active sessions."""
        teams = set()
        # Teams with config.json
        if self.teams_dir.exists():
            for d in self.teams_dir.iterdir():
                if d.is_dir() and (d / "config.json").exists():
                    teams.add(d.name)
        # Teams with only task directories (config may have been deleted)
        if self.tasks_dir.exists():
            for d in self.tasks_dir.iterdir():
                if d.is_dir() and any(d.glob("*.json")):
                    teams.add(d.name)
        # Teams detected from active sessions (via JSONL teamName)
        if session_teams:
            for name in session_teams:
                if name:
                    teams.add(name)
        return sorted(teams)

    def load_team(self, team_name: str, sessions: list | None = None) -> Team | None:
        """Load a team config from disk, or reconstruct from session data."""
        config_path = self.teams_dir / team_name / "config.json"
        if config_path.exists():
            try:
                data = json.loads(config_path.read_text())
                return Team.model_validate(data)
            except Exception as e:
                logger.warning(f"Failed to parse team config {config_path}: {e}")

        # Fallback: reconstruct team from active session subagent data
        if sessions:
            return self._reconstruct_team_from_session(team_name, sessions)
        return None

    def _reconstruct_team_from_session(self, team_name: str, sessions: list) -> Team | None:
        """Reconstruct a Team from subagent JSONL files when config.json is missing."""
        from swarmdash.models import Agent, Team

        # Find the session that belongs to this team
        session = None
        for s in sessions:
            if s.team_name == team_name:
                session = s
                break
        if not session or not session.session_id:
            return None

        # Find the project directory for this session
        project_dir_name = session.project_dir_name or ""
        if not project_dir_name and session.cwd:
            project_dir_name = session.cwd.replace("/", "-").lstrip("-")

        # Locate subagents directory
        subagents_dir = None
        if self.projects_dir.exists():
            for d in self.projects_dir.iterdir():
                if not d.is_dir():
                    continue
                candidate = d / session.session_id / "subagents"
                if candidate.exists():
                    subagents_dir = candidate
                    break

        agents = []
        colors = [
            "#4ade80", "#60a5fa", "#f472b6", "#facc15",
            "#c084fc", "#fb923c", "#34d399", "#f87171",
        ]

        # Add lead agent (the main session)
        agents.append(Agent(
            agentId=f"lead-{session.session_id[:7]}",
            name="lead",
            agentType="lead",
            color=colors[0],
        ))

        # Discover subagents from their JSONL files (newest first)
        seen_names: dict[str, Agent] = {}
        if subagents_dir:
            jsonl_files = sorted(
                subagents_dir.glob("agent-*.jsonl"),
                key=lambda f: f.stat().st_mtime,
                reverse=True,
            )
            for i, jsonl_file in enumerate(jsonl_files):
                agent_id = jsonl_file.stem.replace("agent-", "")
                # Skip compact files (context compaction artifacts)
                if "compact" in agent_id:
                    continue
                agent_name = self._extract_agent_name(jsonl_file, agent_id)
                # Deduplicate: keep only the newest agent per name
                if agent_name in seen_names:
                    continue
                color_idx = (len(agents)) % len(colors)
                agent = Agent(
                    agentId=agent_id,
                    name=agent_name,
                    agentType="general-purpose",
                    color=colors[color_idx],
                )
                seen_names[agent_name] = agent
                agents.append(agent)

        if not agents:
            return None

        return Team(
            name=team_name,
            description=f"Reconstructed from session {session.session_id[:8]}",
            members=agents,
            leadAgentId=agents[0].agent_id,
            leadSessionId=session.session_id,
        )

    @staticmethod
    def _extract_agent_name(jsonl_path: Path, fallback: str) -> str:
        """Extract an agent's display name from its JSONL file."""
        import re

        try:
            with open(jsonl_path) as f:
                # Check first few lines for name patterns
                for _ in range(10):
                    line = f.readline()
                    if not line:
                        break
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    msg = data.get("message", {})
                    if not isinstance(msg, dict):
                        continue
                    content = msg.get("content", "")

                    # Handle string content
                    if isinstance(content, str):
                        # Pattern 1: Your name is "agent-name"
                        m = re.search(r'Your name is "([^"]+)"', content)
                        if m:
                            return m.group(1)
                        # Pattern 2: <teammate-message teammate_id="name"
                        m = re.search(
                            r'teammate_id="([^"]+)"', content
                        )
                        if m:
                            return m.group(1)

                    # Handle list content (tool_use blocks etc.)
                    elif isinstance(content, list):
                        for block in content:
                            if not isinstance(block, dict):
                                continue
                            text = block.get("text", "")
                            if not text:
                                continue
                            m = re.search(
                                r'Your name is "([^"]+)"', text
                            )
                            if m:
                                return m.group(1)
                            m = re.search(
                                r'teammate_id="([^"]+)"', text
                            )
                            if m:
                                return m.group(1)
        except Exception:
            pass
        return fallback

    def load_tasks(self, team_name: str) -> list[Task]:
        """Load all tasks for a team."""
        tasks_path = self.tasks_dir / team_name
        if not tasks_path.exists():
            return []
        tasks = []
        for task_file in sorted(tasks_path.glob("*.json")):
            if task_file.name == ".lock":
                continue
            try:
                data = json.loads(task_file.read_text())
                task = Task.model_validate(data)
                if not task.is_internal:
                    tasks.append(task)
            except Exception as e:
                logger.warning(f"Failed to parse task {task_file}: {e}")
        return tasks

    def load_inbox(self, team_name: str, agent_name: str) -> list[InboxMessage]:
        """Load inbox messages for an agent."""
        inbox_path = self.teams_dir / team_name / "inboxes" / f"{agent_name}.json"
        if not inbox_path.exists():
            return []
        try:
            data = json.loads(inbox_path.read_text())
            if isinstance(data, list):
                return [InboxMessage.model_validate(msg) for msg in data]
        except Exception as e:
            logger.warning(f"Failed to parse inbox {inbox_path}: {e}")
        return []

    # --- Session Discovery ---

    def discover_sessions(self) -> list[Session]:
        """Discover all running Claude Code sessions by combining process list and filesystem."""
        procs = self._get_claude_processes()
        sessions = []
        for proc in procs:
            session = self._match_process_to_session(proc)
            if session:
                sessions.append(session)
        return sessions

    def _get_claude_processes(self) -> list[dict]:
        """Get all running 'claude' processes with metadata via ps."""
        try:
            result = subprocess.run(
                [
                    "ps",
                    "-eo",
                    "pid,etimes,pcpu,pmem,rss,lstart,args",
                    "--sort=-etimes",
                ],
                capture_output=True,
                text=True,
                timeout=5,
            )
            procs = []
            for line in result.stdout.strip().splitlines()[1:]:
                parts = line.split()
                if not parts:
                    continue
                # Format: PID ETIMES PCPU PMEM RSS <lstart: 5 words> ARGS
                if len(parts) < 11:
                    continue
                args_str = " ".join(parts[10:])
                # Match processes where the command is "claude" (with or without flags)
                first_arg = args_str.strip().split()[0] if args_str.strip() else ""
                if first_arg != "claude":
                    continue
                try:
                    pid = int(parts[0])
                    etimes = int(parts[1])
                    pcpu = float(parts[2])
                    # parts[3] is pmem (unused)
                    rss_kb = int(parts[4])
                    lstart = " ".join(parts[5:10])

                    # Get cwd from /proc
                    cwd = ""
                    proc_cwd = Path(f"/proc/{pid}/cwd")
                    try:
                        cwd = str(proc_cwd.resolve())
                    except (PermissionError, OSError):
                        pass

                    procs.append(
                        {
                            "pid": pid,
                            "uptime_seconds": etimes,
                            "cpu_percent": pcpu,
                            "memory_mb": round(rss_kb / 1024, 1),
                            "started_at": lstart,
                            "cwd": cwd,
                        }
                    )
                except (ValueError, IndexError):
                    continue
            return procs
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

    def _match_process_to_session(self, proc: dict) -> Session | None:
        """Match a claude process to its session via debug logs and project dirs."""
        pid = proc["pid"]
        cwd = proc.get("cwd", "")

        # Find project directory name for this cwd
        # Claude Code encodes paths like /home/user/project -> -home-user-project
        project_dir_name = ""
        if cwd:
            project_dir_name = cwd.replace("/", "-").lstrip("-")
        if not project_dir_name:
            project_dir_name = "-"

        # Search for session JSONL in matching project directory
        session_id = ""
        first_prompt = ""
        project_path = cwd

        # Strategy: scan all project dirs and use sessions-index.json to match
        # by projectPath, or fall back to encoded directory name matching.
        candidate_dirs = []
        if self.projects_dir.exists():
            # First try exact encoded match
            exact = self.projects_dir / f"-{project_dir_name}"
            if exact.exists():
                candidate_dirs.append(exact)

            # Then try sessions-index.json in each project dir for projectPath match
            for d in self.projects_dir.iterdir():
                if not d.is_dir() or d in candidate_dirs:
                    continue
                index_file = d / "sessions-index.json"
                if index_file.exists():
                    try:
                        index = json.loads(index_file.read_text())
                        for entry in index.get("entries", []):
                            pp = entry.get("projectPath", "")
                            if pp and (pp == cwd or cwd.startswith(pp + "/")):
                                candidate_dirs.append(d)
                                break
                    except Exception:
                        pass

        # Find most recent JSONL in candidate dirs
        best_jsonl = None
        best_mtime = 0
        for cand_dir in candidate_dirs:
            for jsonl_file in cand_dir.glob("*.jsonl"):
                mtime = jsonl_file.stat().st_mtime
                if mtime > best_mtime:
                    best_mtime = mtime
                    best_jsonl = jsonl_file

        if best_jsonl:
            session_id = best_jsonl.stem
            # Try to get first prompt from sessions-index.json first (faster, cleaner)
            parent_dir = best_jsonl.parent
            index_file = parent_dir / "sessions-index.json"
            if index_file.exists():
                try:
                    index = json.loads(index_file.read_text())
                    for entry in index.get("entries", []):
                        if entry.get("sessionId") == session_id:
                            first_prompt = entry.get("firstPrompt", "")[:120]
                            break
                except Exception:
                    pass

            # Fallback: scan first lines of JSONL for a real user prompt
            if not first_prompt:
                try:
                    with open(best_jsonl) as f:
                        for _ in range(20):  # Check first 20 lines max
                            line = f.readline()
                            if not line:
                                break
                            data = json.loads(line)
                            if data.get("type") != "user":
                                continue
                            msg = data.get("message", {})
                            if not isinstance(msg, dict):
                                continue
                            content = msg.get("content", "")
                            text = ""
                            if isinstance(content, str):
                                text = content.strip()
                            elif isinstance(content, list):
                                for block in content:
                                    if isinstance(block, dict) and block.get("type") == "text":
                                        text = block.get("text", "").strip()
                                        break
                            # Skip command messages and empty content
                            if text and not text.startswith("<command"):
                                first_prompt = text[:120]
                                break
                except Exception:
                    pass

        # Check debug log for activity
        debug_log_size = 0
        last_activity_seconds = 0
        if session_id:
            debug_file = self.debug_dir / f"{session_id}.txt"
            if debug_file.exists():
                try:
                    stat = debug_file.stat()
                    debug_log_size = stat.st_size
                    last_activity_seconds = int(time.time() - stat.st_mtime)
                except OSError:
                    pass

        # Determine status
        if last_activity_seconds < 30:
            status = SessionStatus.active
        elif last_activity_seconds < 300:
            status = SessionStatus.idle
        else:
            status = SessionStatus.dead

        # Check if session has an active team
        team_name = ""
        if session_id:
            # Strategy 1: Check team configs for leadSessionId match
            for team_dir in self.teams_dir.iterdir() if self.teams_dir.exists() else []:
                if not team_dir.is_dir():
                    continue
                config_path = team_dir / "config.json"
                if config_path.exists():
                    try:
                        config = json.loads(config_path.read_text())
                        if config.get("leadSessionId") == session_id:
                            team_name = config.get("name", "")
                            break
                    except Exception:
                        pass

            # Strategy 2: Check JSONL files for teamName (works even if team
            # config was deleted). teamName can appear anywhere in the JSONL
            # (written when a team is created mid-session), so we use binary
            # search of the raw file content for the marker string.
            if not team_name and candidate_dirs:
                for cand_dir in candidate_dirs:
                    specific = cand_dir / f"{session_id}.jsonl"
                    others = sorted(
                        (f for f in cand_dir.glob("*.jsonl") if f != specific),
                        key=lambda f: f.stat().st_mtime,
                        reverse=True,
                    )
                    jsonls = ([specific] if specific.exists() else []) + others

                    for jsonl_file in jsonls:
                        team_name = self._extract_team_from_jsonl(jsonl_file)
                        if team_name:
                            break
                    if team_name:
                        break

        return Session(
            session_id=session_id or f"pid-{pid}",
            pid=pid,
            project_path=project_path,
            project_dir_name=project_dir_name,
            cwd=cwd,
            status=status,
            cpu_percent=proc["cpu_percent"],
            memory_mb=proc["memory_mb"],
            started_at=proc["started_at"],
            uptime_seconds=proc["uptime_seconds"],
            debug_log_size=debug_log_size,
            last_activity_seconds=last_activity_seconds,
            first_prompt=first_prompt,
            team_name=team_name,
        )

    def find_session_jsonl(self, session_id: str, project_dir_name: str) -> Path | None:
        """Find the JSONL file for a given session.

        Looks in the projects directory for the matching project_dir_name,
        then finds the JSONL file matching the session_id.
        """
        if not self.projects_dir.exists():
            return None

        # Try the exact encoded directory name (prefixed with -)
        candidate_dirs = []
        exact = self.projects_dir / f"-{project_dir_name}"
        if exact.exists() and exact.is_dir():
            candidate_dirs.append(exact)

        # Also scan all project dirs for sessions-index.json match
        for d in self.projects_dir.iterdir():
            if not d.is_dir() or d in candidate_dirs:
                continue
            index_file = d / "sessions-index.json"
            if index_file.exists():
                try:
                    index = json.loads(index_file.read_text())
                    for entry in index.get("entries", []):
                        if entry.get("sessionId") == session_id:
                            candidate_dirs.append(d)
                            break
                except Exception:
                    pass

        # Look for the exact JSONL file
        for cand_dir in candidate_dirs:
            jsonl_path = cand_dir / f"{session_id}.jsonl"
            if jsonl_path.exists():
                return jsonl_path

        return None

    # --- Write operations ---

    def send_prompt_to_session(
        self, session_id: str, prompt: str, cwd: str | None = None
    ) -> subprocess.Popen:
        """Send a prompt to a running Claude Code session.

        Returns the Popen handle for streaming stdout.
        """
        cmd = [
            "claude",
            "-p",
            "--resume",
            session_id,
            "--output-format",
            "stream-json",
            "--verbose",
            "--dangerously-skip-permissions",
            prompt,
        ]
        return subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=cwd or None,
        )

    def create_task(
        self,
        team_name: str,
        subject: str,
        description: str = "",
        owner: str = "",
    ) -> Task:
        """Create a new task for a team by writing JSON to the tasks directory."""
        tasks_path = self.tasks_dir / team_name
        tasks_path.mkdir(parents=True, exist_ok=True)

        # Read highwatermark for next ID
        hwm_path = tasks_path / ".highwatermark"
        if hwm_path.exists():
            try:
                next_id = int(hwm_path.read_text().strip()) + 1
            except ValueError:
                next_id = 1
        else:
            # Find the highest existing task ID
            existing_ids = []
            for f in tasks_path.glob("*.json"):
                try:
                    existing_ids.append(int(f.stem))
                except ValueError:
                    pass
            next_id = max(existing_ids, default=0) + 1

        task = Task(
            id=str(next_id),
            subject=subject,
            description=description,
            owner=owner,
            status=TaskStatus.pending,
        )

        task_data = {
            "id": task.id,
            "subject": task.subject,
            "description": task.description,
            "status": task.status.value,
            "owner": task.owner,
            "blocks": [],
            "blockedBy": [],
        }
        (tasks_path / f"{next_id}.json").write_text(json.dumps(task_data, indent=2))
        hwm_path.write_text(str(next_id))

        return task

    def send_inbox_message(
        self,
        team_name: str,
        agent_name: str,
        from_name: str,
        text: str,
    ) -> None:
        """Append a message to an agent's inbox file."""
        inbox_dir = self.teams_dir / team_name / "inboxes"
        inbox_dir.mkdir(parents=True, exist_ok=True)
        inbox_path = inbox_dir / f"{agent_name}.json"

        messages: list[dict] = []
        if inbox_path.exists():
            try:
                messages = json.loads(inbox_path.read_text())
                if not isinstance(messages, list):
                    messages = []
            except Exception:
                messages = []

        from datetime import datetime, timezone

        messages.append(
            {
                "from": from_name,
                "text": text,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "color": "",
                "read": False,
            }
        )
        inbox_path.write_text(json.dumps(messages, indent=2))

    def update_task(
        self,
        team_name: str,
        task_id: str,
        *,
        subject: str | None = None,
        description: str | None = None,
        status: str | None = None,
        owner: str | None = None,
    ) -> Task | None:
        """Update fields of an existing task. Returns updated Task or None."""
        task_file = self.tasks_dir / team_name / f"{task_id}.json"
        if not task_file.exists():
            logger.warning(f"Task file not found: {task_file}")
            return None
        try:
            data = json.loads(task_file.read_text())
            if subject is not None:
                data["subject"] = subject
            if description is not None:
                data["description"] = description
            if status is not None:
                data["status"] = status
            if owner is not None:
                data["owner"] = owner
            task_file.write_text(json.dumps(data, indent=2))
            return Task.model_validate(data)
        except Exception as e:
            logger.warning(f"Failed to update task {task_file}: {e}")
            return None

    def delete_task(self, team_name: str, task_id: str) -> bool:
        """Mark task as deleted. Returns True if successful."""
        result = self.update_task(team_name, task_id, status="deleted")
        return result is not None

    # --- Agent enrichment ---

    def enrich_agents_with_tasks(self, team: Team, tasks: list[Task]) -> None:
        """Derive agent status from their task ownership."""
        for agent in team.members:
            owned_tasks = [t for t in tasks if t.owner == agent.name]
            in_progress = [t for t in owned_tasks if t.status.value == "in_progress"]
            completed = [t for t in owned_tasks if t.status.value == "completed"]

            if in_progress:
                agent.status = AgentStatus.running
                agent.current_task = in_progress[0].subject
            elif completed and not any(
                t for t in owned_tasks if t.status.value in ("pending", "in_progress")
            ):
                agent.status = AgentStatus.completed
                agent.current_task = completed[-1].subject
            elif owned_tasks:
                agent.status = AgentStatus.idle
            else:
                agent.status = AgentStatus.idle

    async def watch(self, team_name: str | None = None) -> None:
        """Watch for file changes and emit events."""
        watch_paths = []
        if team_name:
            team_dir = self.teams_dir / team_name
            task_dir = self.tasks_dir / team_name
            if team_dir.exists():
                watch_paths.append(team_dir)
            if task_dir.exists():
                watch_paths.append(task_dir)
        else:
            if self.teams_dir.exists():
                watch_paths.append(self.teams_dir)
            if self.tasks_dir.exists():
                watch_paths.append(self.tasks_dir)

        if not watch_paths:
            logger.warning("No watch paths found. Waiting for team creation...")
            # Poll until directories appear
            while not self._stop_event.is_set():
                await asyncio.sleep(2)
                watch_paths = []
                if self.teams_dir.exists():
                    watch_paths.append(self.teams_dir)
                if self.tasks_dir.exists():
                    watch_paths.append(self.tasks_dir)
                if watch_paths:
                    break

        if self._stop_event.is_set():
            return

        async for changes in awatch(*watch_paths, stop_event=self._stop_event):
            for change_type, path in changes:
                path = Path(path)
                if path.suffix != ".json" or path.name == ".lock":
                    continue
                self._notify(
                    "file_changed",
                    {
                        "change_type": change_type.name,
                        "path": str(path),
                        "team_name": team_name or self._extract_team_name(path),
                    },
                )

    @staticmethod
    def _extract_team_from_jsonl(jsonl_path: Path) -> str:
        """Extract teamName from a JSONL file by scanning for the marker string.

        Uses chunked binary reading to efficiently find teamName in large files.
        """
        marker = b'"teamName"'
        chunk_size = 256 * 1024  # 256KB chunks
        try:
            with open(jsonl_path, "rb") as f:
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    if marker not in chunk:
                        continue
                    # Found marker in chunk — decode and parse the lines
                    text = chunk.decode("utf-8", errors="replace")
                    for line in text.splitlines():
                        if '"teamName"' not in line:
                            continue
                        try:
                            data = json.loads(line)
                            tn = data.get("teamName", "")
                            if tn:
                                return tn
                        except Exception:
                            # Line might be split across chunks — try partial JSON
                            import re

                            m = re.search(r'"teamName"\s*:\s*"([^"]+)"', line)
                            if m:
                                return m.group(1)
        except Exception:
            pass
        return ""

    def _extract_team_name(self, path: Path) -> str:
        """Extract team name from a file path like ~/.claude/teams/foo/config.json."""
        parts = path.parts
        for marker in ("teams", "tasks"):
            if marker in parts:
                idx = parts.index(marker)
                if idx + 1 < len(parts):
                    return parts[idx + 1]
        return ""

    def stop(self) -> None:
        self._stop_event.set()
