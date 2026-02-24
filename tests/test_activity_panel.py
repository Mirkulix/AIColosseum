"""Tests for the ActivityPanel and ActivityWorker."""

import json
import time

import pytest
from PySide6.QtWidgets import QApplication

from swarmdash.models import ActivityEvent, TokenUsage
from swarmdash.parsers.jsonl_parser import JsonlParser


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class TestActivityWorkerDetectsNewLines:
    """Test that ActivityWorker detects new lines appended to JSONL."""

    def test_worker_emits_events(self, qapp, tmp_path):
        from swarmdash.qt.widgets.activity_panel import ActivityWorker

        jsonl_path = tmp_path / "test.jsonl"
        jsonl_path.write_text("")  # Empty file

        worker = ActivityWorker(jsonl_path, "test-session")
        received = []
        worker.new_event.connect(lambda evt: received.append(evt))
        worker.start()

        # Give worker time to start and seek to end
        time.sleep(0.3)

        # Append a line
        with open(jsonl_path, "a") as f:
            event_data = {
                "type": "assistant",
                "message": {
                    "content": [
                        {"type": "tool_use", "name": "Read", "input": {"file_path": "/a.py"}}
                    ]
                },
            }
            f.write(json.dumps(event_data) + "\n")
            f.flush()

        # Wait for worker to pick it up + process cross-thread signals
        for _ in range(20):
            time.sleep(0.1)
            qapp.processEvents()
            if received:
                break

        worker.stop()
        worker.wait(2000)

        assert len(received) >= 1
        assert received[0].event_type == "tool_call"
        assert received[0].session_id == "test-session"

    def test_worker_ignores_malformed_json(self, qapp, tmp_path):
        from swarmdash.qt.widgets.activity_panel import ActivityWorker

        jsonl_path = tmp_path / "test2.jsonl"
        jsonl_path.write_text("")

        worker = ActivityWorker(jsonl_path, "test-session")
        received = []
        worker.new_event.connect(lambda evt: received.append(evt))
        worker.start()

        time.sleep(0.3)

        with open(jsonl_path, "a") as f:
            f.write("this is not valid json\n")
            f.write('{"type": "system", "message": {"durationMs": 1000}}\n')
            f.flush()

        # Process cross-thread signals
        for _ in range(20):
            time.sleep(0.1)
            qapp.processEvents()
            if received:
                break

        worker.stop()
        worker.wait(2000)

        # Only the valid line should produce an event
        assert len(received) == 1
        assert received[0].event_type == "turn_complete"


class TestParserAllEventTypes:
    """Verify the parser handles all 5 event types correctly."""

    def test_all_event_types(self):
        events = [
            (
                {
                    "type": "assistant",
                    "message": {
                        "content": [
                            {"type": "tool_use", "name": "Edit", "input": {"file_path": "/x.py"}}
                        ]
                    },
                },
                "tool_call",
            ),
            (
                {
                    "type": "assistant",
                    "message": {"content": [{"type": "text", "text": "Response text here."}]},
                },
                "text",
            ),
            (
                {
                    "type": "progress",
                    "message": {"content": "Working on analysis"},
                },
                "progress",
            ),
            (
                {
                    "type": "system",
                    "message": {"durationMs": 5000},
                },
                "turn_complete",
            ),
            (
                {
                    "type": "assistant",
                    "message": {
                        "content": [],
                        "usage": {"input_tokens": 100, "output_tokens": 50},
                    },
                },
                "token_usage",
            ),
        ]

        for data, expected_type in events:
            event = JsonlParser.parse_line(data)
            assert event is not None, f"Expected event for type {expected_type}"
            assert event.event_type == expected_type

    def test_unknown_type_returns_none(self):
        data = {"type": "heartbeat", "message": {}}
        assert JsonlParser.parse_line(data) is None

    def test_user_type_returns_none(self):
        data = {
            "type": "user",
            "message": {"content": "Hello"},
        }
        assert JsonlParser.parse_line(data) is None


class TestTokenUsageModel:
    """Test TokenUsage model fields and defaults."""

    def test_default_values(self):
        usage = TokenUsage()
        assert usage.input_tokens == 0
        assert usage.output_tokens == 0
        assert usage.cache_read_tokens == 0
        assert usage.cache_creation_tokens == 0

    def test_accumulation(self):
        totals = TokenUsage()
        usages = [
            TokenUsage(input_tokens=100, output_tokens=50),
            TokenUsage(input_tokens=200, output_tokens=80, cache_read_tokens=150),
        ]
        for u in usages:
            totals = TokenUsage(
                input_tokens=totals.input_tokens + u.input_tokens,
                output_tokens=totals.output_tokens + u.output_tokens,
                cache_read_tokens=totals.cache_read_tokens + u.cache_read_tokens,
                cache_creation_tokens=totals.cache_creation_tokens + u.cache_creation_tokens,
            )
        assert totals.input_tokens == 300
        assert totals.output_tokens == 130
        assert totals.cache_read_tokens == 150


class TestActivityEventModel:
    """Test ActivityEvent model creation."""

    def test_minimal_event(self):
        event = ActivityEvent(event_type="test", summary="A test event")
        assert event.event_type == "test"
        assert event.summary == "A test event"
        assert event.timestamp is None
        assert event.details == {}
        assert event.session_id == ""

    def test_full_event(self):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        event = ActivityEvent(
            timestamp=now,
            event_type="tool_call",
            summary="Called Edit: main.py",
            details={"tool_calls": [{"name": "Edit", "input": {}}]},
            session_id="sess-123",
        )
        assert event.timestamp == now
        assert event.session_id == "sess-123"
        assert len(event.details["tool_calls"]) == 1
