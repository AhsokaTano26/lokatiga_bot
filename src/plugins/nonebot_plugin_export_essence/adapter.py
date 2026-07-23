"""NapCat API adapter for essence message operations.

Encapsulates all NapCat / OneBot V11 API calls so that upstream API
changes only require edits in this single file.
"""

import json
from typing import Any, Optional

from nonebot.adapters.onebot.v11 import Bot
from nonebot.log import logger

from .models import EssenceMessage


class NapCatAdapter:
    """Adapter for communicating with NapCat via OneBot V11 API."""

    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    async def fetch_messages(self, group_id: int) -> list[EssenceMessage]:
        """Fetch and parse all essence messages for a group.

        Handles automatic pagination if the API supports it, otherwise
        falls back to a single request.
        """
        raw_list = await self._get_all_essence_msg_list(group_id)
        messages: list[EssenceMessage] = []

        for raw in raw_list:
            try:
                msg = self._parse_essence(raw)

                # If the essence list did not include message content,
                # fetch the full message separately.
                if not msg.message_content:
                    try:
                        full = await self._get_msg(msg.message_id)
                        content = full.get("message", full.get("msg_content", []))
                        if isinstance(content, str):
                            content = json.loads(content)
                        msg.message_content = content
                    except Exception as exc:
                        logger.warning(
                            "Failed to fetch msg content for id=%s: %s",
                            msg.message_id,
                            exc,
                        )

                messages.append(msg)
            except Exception as exc:
                logger.warning("Skipping malformed essence entry: %s", exc)

        return messages

    # ------------------------------------------------------------------
    # Internal API calls
    # ------------------------------------------------------------------

    async def _get_essence_msg_list(
        self, group_id: int, offset: Optional[int] = None, count: Optional[int] = None
    ) -> list[dict[str, Any]]:
        """Call the NapCat *get_essence_msg_list* endpoint."""
        params: dict[str, Any] = {"group_id": group_id}
        if offset is not None:
            params["offset"] = offset
        if count is not None:
            params["count"] = count

        result = await self.bot.call_api("get_essence_msg_list", **params)
        return self._unwrap(result) or []

    async def _get_msg(self, message_id: int) -> dict[str, Any]:
        """Call the OneBot V11 *get_msg* endpoint."""
        result = await self.bot.call_api("get_msg", message_id=message_id)
        return self._unwrap(result) or {}

    # ------------------------------------------------------------------
    # Pagination
    # ------------------------------------------------------------------

    async def _get_all_essence_msg_list(self, group_id: int) -> list[dict[str, Any]]:
        """Fetch all essence messages with optional pagination."""
        logger.info("Fetching essence messages for group %s …", group_id)

        # Try paginated requests first.
        try:
            all_msgs: list[dict[str, Any]] = []
            page_size = 100
            offset = 0

            while True:
                page = await self._get_essence_msg_list(
                    group_id, offset=offset, count=page_size
                )
                if not page:
                    break
                all_msgs.extend(page)
                if len(page) < page_size:
                    break
                offset += page_size

            logger.info("Fetched %d essence messages (paginated).", len(all_msgs))
            return all_msgs
        except Exception as exc:
            logger.debug(
                "Pagination not supported (%s), falling back to single call.", exc
            )

        # Fallback: single request (no pagination support).
        result = await self._get_essence_msg_list(group_id)
        logger.info("Fetched %d essence messages (single batch).", len(result))
        return result

    # ------------------------------------------------------------------
    # Parsing & response unwrapping
    # ------------------------------------------------------------------

    @staticmethod
    def _unwrap(result: Any) -> Any:
        """Extract the ``data`` field from a OneBot V11 response wrapper.

        Some adapters return ``{"status": "ok", "data": …}`` while
        newer ones return the payload directly.  This helper normalises
        both forms.
        """
        if isinstance(result, dict) and "data" in result:
            return result["data"]
        return result

    def _parse_essence(self, raw: dict[str, Any]) -> EssenceMessage:
        """Convert a raw API dict to an :class:`EssenceMessage`.

        Override this method if upstream field names change.
        """
        message_id = int(raw.get("message_id") or raw.get("msg_id", 0))
        sender_id = int(raw.get("sender_id") or raw.get("sender_uid", 0))
        sender_nick = str(raw.get("sender_nick") or raw.get("sender_name", ""))
        sender_time = int(raw.get("sender_time", 0))

        operator_id = int(raw.get("operator_id") or raw.get("operator_uid", 0))
        operator_nick = str(raw.get("operator_nick") or raw.get("operator_name", ""))
        operator_time = int(raw.get("operator_time", 0))

        msg_content = raw.get("msg_content") or raw.get("message_content", [])
        if isinstance(msg_content, str):
            try:
                msg_content = json.loads(msg_content)
            except (json.JSONDecodeError, TypeError):
                msg_content = []

        return EssenceMessage(
            message_id=message_id,
            sender_id=sender_id,
            sender_nick=sender_nick,
            sender_time=sender_time,
            operator_id=operator_id,
            operator_nick=operator_nick,
            operator_time=operator_time,
            message_content=msg_content if isinstance(msg_content, list) else [],
            raw_data=raw,
        )
