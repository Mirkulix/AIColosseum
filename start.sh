#!/usr/bin/env bash
# SwarmDash — Terminal Dashboard for Claude Code Agent Swarms
# Usage: ./start.sh [watch|sessions|list-teams|gui] [TEAM_NAME]

set -euo pipefail
cd "$(dirname "$0")"

# Install dependencies if needed
if [ ! -d ".venv" ]; then
    echo "Installing dependencies..."
    uv sync
fi

CMD="${1:-watch}"
shift 2>/dev/null || true

exec uv run swarmdash "$CMD" "$@"
