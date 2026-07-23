"""Data models for essence messages."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

# China Standard Time (UTC+8) — QQ timestamps are typically displayed in CST
_CST = timezone(timedelta(hours=8))


@dataclass
class EssenceMessage:
    """Represents a single essence message from a group chat.

    Attributes:
        message_id: Unique message ID from the API.
        sender_id: QQ number of the message sender.
        sender_nick: Display name of the sender.
        sender_time: Unix timestamp of when the message was sent.
        operator_id: QQ number of the user who set this as essence.
        operator_nick: Display name of the operator.
        operator_time: Unix timestamp of when the message was set as essence.
        message_content: OneBot V11 message segment array.
        raw_data: Raw API response dict, preserved for debugging.
    """

    message_id: int
    sender_id: int
    sender_nick: str
    sender_time: int
    operator_id: int
    operator_nick: str
    operator_time: int
    message_content: list[dict[str, Any]] = field(default_factory=list)
    raw_data: dict[str, Any] = field(default_factory=dict)

    @property
    def sent_at(self) -> datetime:
        return datetime.fromtimestamp(self.sender_time, tz=_CST)

    @property
    def set_at(self) -> datetime:
        return datetime.fromtimestamp(self.operator_time, tz=_CST)

    @property
    def sent_time_str(self) -> str:
        return self.sent_at.strftime("%Y-%m-%d %H:%M:%S")

    @property
    def set_time_str(self) -> str:
        return self.set_at.strftime("%Y-%m-%d %H:%M:%S")

    @property
    def short_time_str(self) -> str:
        """Short time string for display (e.g. '13:40')."""
        return self.sent_at.strftime("%H:%M")

    @property
    def short_set_time_str(self) -> str:
        return self.set_at.strftime("%H:%M")


@dataclass
class ExportResult:
    """Result summary of an export operation.

    Attributes:
        total: Total number of essence messages found.
        success: Number of successfully exported messages.
        failed: Number of messages that failed to export.
        errors: List of (index, error_message) tuples for failures.
    """

    total: int = 0
    success: int = 0
    failed: int = 0
    errors: list[tuple[int, str]] = field(default_factory=list)
