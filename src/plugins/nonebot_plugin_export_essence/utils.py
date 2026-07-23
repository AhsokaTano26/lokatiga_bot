"""Utility functions."""

import hashlib
import re
from pathlib import Path

from .models import EssenceMessage

# Characters not allowed in filenames on Windows / Unix
_INVALID_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|]')


def sanitize_filename(name: str) -> str:
    """Replace filename-invalid characters with underscores."""
    return _INVALID_FILENAME_CHARS.sub("_", name)


def compute_short_hash(message: EssenceMessage) -> str:
    """Return an 8-character hex hash for the message.

    Uses the message_id as the unique input since it is already unique
    per message within a group.
    """
    raw = str(message.message_id).encode()
    return hashlib.md5(raw).hexdigest()[:8]


def generate_filename(message: EssenceMessage) -> str:
    """Generate an output filename for an essence message card.

    Format: ``精华人名称-精华时间-Hash前8位.png``
    """
    nick = sanitize_filename(message.sender_nick) or "unknown"
    time_part = message.sent_at.strftime("%Y-%m-%d %H-%M-%S")
    msg_hash = compute_short_hash(message)
    # Truncate nickname to avoid overly long filenames
    if len(nick.encode("utf-8")) > 80:
        nick = nick[:20] + "_trunc"
    return f"{nick}-{time_part}-{msg_hash}.png"


def ensure_dir(path: str) -> None:
    """Create the directory at *path* if it does not exist."""
    Path(path).mkdir(parents=True, exist_ok=True)
