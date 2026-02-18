"""Bottom status bar with team info and keybindings."""

from textual.widgets import Static

from swarmdash.state import SwarmState


class SwarmStatusBar(Static):
    """Shows team summary and available keybindings."""

    def __init__(self, state: SwarmState, **kwargs) -> None:
        super().__init__(**kwargs)
        self.state = state

    def render(self) -> str:
        summary = self.state.summary()
        return (
            f" Sessions: {summary['sessions']} "
            f"([green]{summary['active_sessions']}[/] active) | "
            f"Team: [bold]{summary['team']}[/] | "
            f"Agents: {summary['agents']} | "
            f"[dim]1 Sessions  2 Swarm  ↑↓ select  Enter detail  Esc back  r refresh  q quit[/]"
        )
