"""CLI interface for SwarmDash."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from swarmdash import __version__
from swarmdash.watcher import SwarmWatcher

app = typer.Typer(
    name="swarmdash",
    help="Terminal Dashboard for Claude Code Agent Swarms",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"SwarmDash v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None, "--version", "-v", callback=version_callback, is_eager=True, help="Show version"
    ),
) -> None:
    """SwarmDash — Terminal Dashboard for Claude Code Agent Swarms."""


@app.command()
def watch(
    team_name: Optional[str] = typer.Argument(
        None, help="Team name to watch (auto-discovers if not provided)"
    ),
    claude_dir: Optional[Path] = typer.Option(
        None, "--claude-dir", help="Custom ~/.claude directory path"
    ),
) -> None:
    """Watch a Claude Code agent swarm in real-time."""
    from swarmdash.app import SwarmDashApp

    app = SwarmDashApp(team_name=team_name, claude_dir=claude_dir)
    app.run()


@app.command()
def list_teams(
    claude_dir: Optional[Path] = typer.Option(
        None, "--claude-dir", help="Custom ~/.claude directory path"
    ),
) -> None:
    """List all active Claude Code teams."""
    watcher = SwarmWatcher(claude_dir or Path.home() / ".claude")
    teams = watcher.discover_teams()

    if not teams:
        console.print("[yellow]No active teams found.[/]")
        console.print("[dim]Start a Claude Code swarm to see teams here.[/]")
        return

    table = Table(title="Active Teams")
    table.add_column("Team", style="bold")
    table.add_column("Agents")
    table.add_column("Description")

    for team_name in teams:
        team = watcher.load_team(team_name)
        if team:
            table.add_row(team.name, str(team.agent_count), team.description or "—")

    console.print(table)


@app.command()
def sessions(
    claude_dir: Optional[Path] = typer.Option(
        None, "--claude-dir", help="Custom ~/.claude directory path"
    ),
) -> None:
    """List all running Claude Code sessions on this system."""
    watcher = SwarmWatcher(claude_dir or Path.home() / ".claude")
    found = watcher.discover_sessions()

    if not found:
        console.print("[yellow]No running Claude Code sessions found.[/]")
        return

    table = Table(title="Claude Code Sessions")
    table.add_column("", width=1)
    table.add_column("PID", style="cyan")
    table.add_column("Project", style="bold")
    table.add_column("Status")
    table.add_column("Uptime", justify="right")
    table.add_column("CPU%", justify="right")
    table.add_column("Mem", justify="right")
    table.add_column("Team")
    table.add_column("Prompt", max_width=40)

    status_icons = {"active": "[green]●[/]", "idle": "[yellow]○[/]", "dead": "[red]✗[/]"}

    for s in found:
        project = s.cwd.split("/")[-1] if s.cwd else "?"
        uptime = _format_uptime(s.uptime_seconds)
        prompt = s.first_prompt[:40] + "…" if len(s.first_prompt) > 40 else (s.first_prompt or "—")
        table.add_row(
            status_icons.get(s.status.value, "?"),
            str(s.pid),
            project,
            s.status.value,
            uptime,
            f"{s.cpu_percent:.1f}",
            f"{s.memory_mb:.0f}MB",
            s.team_name or "—",
            prompt,
        )

    console.print(table)


def _format_uptime(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    hours = seconds // 3600
    if hours < 24:
        return f"{hours}h {(seconds % 3600) // 60}m"
    return f"{hours // 24}d {hours % 24}h"


@app.command()
def gui(
    team_name: Optional[str] = typer.Argument(
        None, help="Team name to focus on (shows all if not provided)"
    ),
    claude_dir: Optional[Path] = typer.Option(
        None, "--claude-dir", help="Custom ~/.claude directory path"
    ),
) -> None:
    """Launch the SwarmDash Qt GUI."""
    from swarmdash.qt.main import run_gui

    run_gui(team_name=team_name, claude_dir=claude_dir)


if __name__ == "__main__":
    app()
