"""Parser for Claude Code session JSONL files."""

from __future__ import annotations

from datetime import datetime, timezone

from swarmdash.models import ActivityEvent, TokenUsage


class JsonlParser:
    """Static methods to parse JSONL event dicts into ActivityEvent objects."""

    @staticmethod
    def parse_line(data: dict) -> ActivityEvent | None:
        """Parse a single JSONL line (already deserialized) into an ActivityEvent.

        Returns None if the line is not a recognized event type.
        """
        msg_type = data.get("type", "")
        message = data.get("message", {})
        if not isinstance(message, dict):
            message = {}

        timestamp = JsonlParser._extract_timestamp(data)

        # assistant message with content blocks
        if msg_type == "assistant":
            content = message.get("content", [])
            if not isinstance(content, list):
                return None

            # Check for tool_use blocks first
            tool_calls = JsonlParser.extract_tool_calls(content)
            if tool_calls:
                names = [tc["name"] for tc in tool_calls]
                # Show first tool call details
                first = tool_calls[0]
                file_hint = ""
                inp = first.get("input", {})
                if isinstance(inp, dict):
                    for key in ("file_path", "path", "command"):
                        val = inp.get(key, "")
                        if val:
                            # Show just the filename for paths
                            if "/" in str(val):
                                file_hint = str(val).rsplit("/", 1)[-1]
                            else:
                                file_hint = str(val)[:60]
                            break

                if len(names) == 1:
                    summary = f"Called {names[0]}"
                    if file_hint:
                        summary += f": {file_hint}"
                else:
                    summary = f"Called {names[0]} + {len(names) - 1} more"

                return ActivityEvent(
                    timestamp=timestamp,
                    event_type="tool_call",
                    summary=summary,
                    details={"tool_calls": tool_calls},
                )

            # Text-only response
            text = JsonlParser.extract_text(content)
            if text:
                truncated = text[:200] + "..." if len(text) > 200 else text
                return ActivityEvent(
                    timestamp=timestamp,
                    event_type="text",
                    summary=truncated,
                    details={"text": text},
                )

            # Check for token usage on assistant messages
            usage = JsonlParser.extract_token_usage(message)
            if usage:
                total = usage.input_tokens + usage.output_tokens
                return ActivityEvent(
                    timestamp=timestamp,
                    event_type="token_usage",
                    summary=(
                        f"Tokens: {total:,} (in:{usage.input_tokens:,} out:{usage.output_tokens:,})"
                    ),
                    details={
                        "input_tokens": usage.input_tokens,
                        "output_tokens": usage.output_tokens,
                        "cache_read_tokens": usage.cache_read_tokens,
                        "cache_creation_tokens": usage.cache_creation_tokens,
                    },
                )

        # progress events (subagent activity)
        if msg_type == "progress":
            content = message.get("content", "")
            if isinstance(content, str) and content:
                return ActivityEvent(
                    timestamp=timestamp,
                    event_type="progress",
                    summary=f"Subagent working on: {content[:150]}",
                    details={"content": content},
                )

        # system events with turn_duration
        if msg_type == "system":
            duration_ms = message.get("durationMs")
            if duration_ms is not None:
                duration_s = duration_ms / 1000
                return ActivityEvent(
                    timestamp=timestamp,
                    event_type="turn_complete",
                    summary=f"Turn completed in {duration_s:.1f}s",
                    details={"duration_ms": duration_ms},
                )

        return None

    @staticmethod
    def extract_tool_calls(content_blocks: list) -> list[dict]:
        """Extract tool_use blocks from a content array.

        Returns a list of dicts with 'name' and 'input' keys.
        """
        tools = []
        for block in content_blocks:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                tools.append(
                    {
                        "name": block.get("name", "unknown"),
                        "input": block.get("input", {}),
                    }
                )
        return tools

    @staticmethod
    def extract_text(content_blocks: list) -> str:
        """Extract concatenated text from text blocks in a content array."""
        parts = []
        for block in content_blocks:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                text = block.get("text", "")
                if text:
                    parts.append(text)
        return "\n".join(parts)

    @staticmethod
    def extract_token_usage(message: dict) -> TokenUsage | None:
        """Extract token usage from a message's usage field.

        Returns None if no usage data is present.
        """
        usage = message.get("usage", {})
        if not isinstance(usage, dict):
            return None

        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)

        if not input_tokens and not output_tokens:
            return None

        return TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=usage.get("cache_read_input_tokens", 0),
            cache_creation_tokens=usage.get("cache_creation_input_tokens", 0),
        )

    @staticmethod
    def _extract_timestamp(data: dict) -> datetime | None:
        """Try to extract a timestamp from a JSONL event dict."""
        # Claude Code JSONL may store timestamps as ISO strings or epoch ms
        ts = data.get("timestamp")
        if ts is None:
            return None
        if isinstance(ts, (int, float)):
            # Epoch milliseconds
            try:
                return datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            except (ValueError, OSError):
                return None
        if isinstance(ts, str):
            try:
                return datetime.fromisoformat(ts)
            except ValueError:
                return None
        return None
