"""Main swarm overview — agent list with status and current task."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import DataTable, Static

from swarmdash.models import AgentStatus
from swarmdash.state import SwarmState

STATUS_ICONS = {
    AgentStatus.running: "[bold green]●[/]",
    AgentStatus.idle: "[dim]○[/]",
    AgentStatus.completed: "[bold blue]✓[/]",
    AgentStatus.unknown: "[dim yellow]?[/]",
}


class SwarmView(Vertical):
    """Displays the list of agents in the current swarm."""

    BINDINGS = [
        Binding("enter", "select_agent", "Open Detail"),
    ]

    class AgentSelected(Message):
        def __init__(self, agent_name: str) -> None:
            self.agent_name = agent_name
            super().__init__()

    def __init__(self, state: SwarmState) -> None:
        super().__init__()
        self.state = state

    def compose(self) -> ComposeResult:
        yield Static("[bold]Agents[/]", id="swarm-header")
        yield DataTable(id="agent-table")

    def on_mount(self) -> None:
        table = self.query_one("#agent-table", DataTable)
        table.cursor_type = "row"
        table.add_columns("", "Agent", "Type", "Status", "Task")
        self.refresh_table()

    def refresh_table(self) -> None:
        table = self.query_one("#agent-table", DataTable)
        table.clear()
        for agent in self.state.agents:
            icon = STATUS_ICONS.get(agent.status, "?")
            table.add_row(
                icon,
                agent.name,
                agent.agent_type,
                agent.status.value,
                agent.current_task or "—",
                key=agent.name,
            )

    def action_select_agent(self) -> None:
        table = self.query_one("#agent-table", DataTable)
        if table.cursor_row is not None and self.state.agents:
            row_key, _ = table.coordinate_to_cell_key(table.cursor_coordinate)
            self.post_message(self.AgentSelected(str(row_key)))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        self.post_message(self.AgentSelected(str(event.row_key.value)))
