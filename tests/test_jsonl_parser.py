"""Tests for the JSONL parser."""

from swarmdash.parsers.jsonl_parser import JsonlParser


class TestParseToolCall:
    """Test parsing assistant messages with tool_use blocks."""

    def test_single_tool_call(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "name": "Edit",
                        "input": {"file_path": "/home/user/project/watcher.py"},
                    }
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "tool_call"
        assert "Edit" in event.summary
        assert "watcher.py" in event.summary
        assert len(event.details["tool_calls"]) == 1

    def test_multiple_tool_calls(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "tool_use", "name": "Read", "input": {"path": "/tmp/a.py"}},
                    {"type": "tool_use", "name": "Edit", "input": {"path": "/tmp/b.py"}},
                    {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "tool_call"
        assert "Read" in event.summary
        assert "+ 2 more" in event.summary
        assert len(event.details["tool_calls"]) == 3

    def test_tool_call_with_command(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "tool_use", "name": "Bash", "input": {"command": "uv run pytest"}},
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert "Bash" in event.summary
        assert "uv run pytest" in event.summary


class TestParseText:
    """Test parsing assistant messages with text blocks."""

    def test_simple_text(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "text", "text": "Hello, I will help you with that."},
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "text"
        assert "Hello, I will help you with that." in event.summary

    def test_long_text_truncated(self):
        long_text = "x" * 300
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "text", "text": long_text},
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "text"
        assert len(event.summary) <= 204  # 200 + "..."
        assert event.summary.endswith("...")

    def test_empty_text_ignored(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "text", "text": ""},
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        # Empty text with no usage -> None
        assert event is None


class TestParseProgress:
    """Test parsing progress events."""

    def test_progress_event(self):
        data = {
            "type": "progress",
            "message": {
                "content": "Analyzing the codebase structure",
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "progress"
        assert "Subagent working on:" in event.summary
        assert "Analyzing the codebase" in event.summary

    def test_empty_progress_ignored(self):
        data = {
            "type": "progress",
            "message": {
                "content": "",
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is None


class TestParseTurnComplete:
    """Test parsing system events with turn duration."""

    def test_turn_complete(self):
        data = {
            "type": "system",
            "message": {
                "durationMs": 3700,
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "turn_complete"
        assert "3.7s" in event.summary
        assert event.details["duration_ms"] == 3700

    def test_system_without_duration_ignored(self):
        data = {
            "type": "system",
            "message": {
                "content": "some system message",
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is None


class TestParseTokenUsage:
    """Test parsing token usage from assistant messages."""

    def test_token_usage(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [],
                "usage": {
                    "input_tokens": 1500,
                    "output_tokens": 300,
                    "cache_read_input_tokens": 1000,
                    "cache_creation_input_tokens": 200,
                },
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.event_type == "token_usage"
        assert "1,800" in event.summary  # total
        assert event.details["input_tokens"] == 1500
        assert event.details["output_tokens"] == 300
        assert event.details["cache_read_tokens"] == 1000
        assert event.details["cache_creation_tokens"] == 200

    def test_zero_tokens_ignored(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [],
                "usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                },
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is None


class TestExtractHelpers:
    """Test the static helper methods."""

    def test_extract_tool_calls(self):
        blocks = [
            {"type": "text", "text": "hello"},
            {"type": "tool_use", "name": "Read", "input": {"path": "/tmp/x"}},
            {"type": "tool_use", "name": "Edit", "input": {}},
            "not a dict",
        ]
        tools = JsonlParser.extract_tool_calls(blocks)
        assert len(tools) == 2
        assert tools[0]["name"] == "Read"
        assert tools[1]["name"] == "Edit"

    def test_extract_text(self):
        blocks = [
            {"type": "text", "text": "Hello"},
            {"type": "tool_use", "name": "Read", "input": {}},
            {"type": "text", "text": "World"},
        ]
        text = JsonlParser.extract_text(blocks)
        assert text == "Hello\nWorld"

    def test_extract_text_empty(self):
        blocks = [{"type": "tool_use", "name": "Read", "input": {}}]
        text = JsonlParser.extract_text(blocks)
        assert text == ""

    def test_extract_token_usage(self):
        msg = {
            "usage": {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_read_input_tokens": 80,
                "cache_creation_input_tokens": 10,
            }
        }
        usage = JsonlParser.extract_token_usage(msg)
        assert usage is not None
        assert usage.input_tokens == 100
        assert usage.output_tokens == 50
        assert usage.cache_read_tokens == 80
        assert usage.cache_creation_tokens == 10

    def test_extract_token_usage_missing(self):
        msg = {}
        usage = JsonlParser.extract_token_usage(msg)
        assert usage is None

    def test_extract_token_usage_invalid(self):
        msg = {"usage": "not a dict"}
        usage = JsonlParser.extract_token_usage(msg)
        assert usage is None


class TestTimestamp:
    """Test timestamp extraction."""

    def test_epoch_ms_timestamp(self):
        data = {
            "type": "system",
            "timestamp": 1771411184290,
            "message": {"durationMs": 1000},
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.timestamp is not None

    def test_iso_timestamp(self):
        data = {
            "type": "system",
            "timestamp": "2026-02-18T10:00:00+00:00",
            "message": {"durationMs": 2000},
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.timestamp is not None

    def test_no_timestamp(self):
        data = {
            "type": "system",
            "message": {"durationMs": 500},
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert event.timestamp is None


class TestMalformedInput:
    """Test handling of malformed or unexpected input."""

    def test_unknown_type(self):
        data = {"type": "unknown_event", "message": {}}
        event = JsonlParser.parse_line(data)
        assert event is None

    def test_empty_dict(self):
        data = {}
        event = JsonlParser.parse_line(data)
        assert event is None

    def test_missing_message(self):
        data = {"type": "assistant"}
        event = JsonlParser.parse_line(data)
        assert event is None

    def test_message_not_dict(self):
        data = {"type": "assistant", "message": "string instead of dict"}
        event = JsonlParser.parse_line(data)
        assert event is None

    def test_content_not_list(self):
        data = {"type": "assistant", "message": {"content": "string"}}
        event = JsonlParser.parse_line(data)
        assert event is None

    def test_tool_call_missing_name(self):
        data = {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "tool_use", "input": {}},
                ]
            },
        }
        event = JsonlParser.parse_line(data)
        assert event is not None
        assert "unknown" in event.details["tool_calls"][0]["name"]
