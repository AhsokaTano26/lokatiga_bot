"""Orchestrates the full essence-message export workflow."""

from pathlib import Path
from typing import Optional

from nonebot.adapters.onebot.v11 import Bot
from nonebot.log import logger

from .adapter import NapCatAdapter
from .config import ExportConfig
from .downloader import Downloader
from .models import EssenceMessage, ExportResult
from .renderer import DarkRenderer
from .utils import ensure_dir, generate_filename


class Exporter:
    """High-level coordinator for the export pipeline.

    Steps:
        1. Fetch all essence messages via the NapCat adapter.
        2. Download avatars and embedded images.
        3. Render each message to a dark-theme image card.
        4. Save images to the output directory.
    """

    def __init__(self, bot: Bot, config: ExportConfig) -> None:
        self.bot = bot
        self.config = config
        self.adapter = NapCatAdapter(bot)
        self.renderer = DarkRenderer(config)
        self._downloader: Optional[Downloader] = None

    @property
    def downloader(self) -> Downloader:
        if self._downloader is None:
            self._downloader = Downloader()
        return self._downloader

    async def run(self, group_id: int) -> ExportResult:
        """Execute the full export workflow.

        Args:
            group_id: Target group QQ number.

        Returns:
            An ExportResult summarising successes and failures.
        """
        result = ExportResult()

        # 1. Fetch essence messages
        logger.info("Fetching essence messages for group %s …", group_id)
        messages = await self.adapter.fetch_messages(group_id)
        result.total = len(messages)
        logger.info("Found %d essence messages.", result.total)

        if not messages:
            return result

        # 2. Sort messages by send time (oldest first)
        messages.sort(key=lambda m: m.sender_time)

        # 3. Prepare output directory
        output_path = Path(self.config.output_dir).resolve()
        ensure_dir(str(output_path))

        # 4. Collect all unique image URLs across messages
        image_url_map = self._collect_image_urls(messages)

        # 5. Download all images (batch)
        image_cache: dict[str, bytes] = {}
        if image_url_map:
            logger.info("Downloading %d unique images …", len(image_url_map))
        for file_id, url in image_url_map.items():
            data = await self.downloader.download_image(url)
            if data:
                image_cache[file_id] = data
                image_cache[url] = data  # allow lookup by either key

        # 6. Avatar cache
        avatar_cache: dict[int, Optional[bytes]] = {}

        # 7. Render each message
        for idx, msg in enumerate(messages, start=1):
            try:
                # Download sender avatar (cached)
                if msg.sender_id not in avatar_cache:
                    avatar_cache[msg.sender_id] = await self.downloader.download_avatar(
                        msg.sender_id
                    )

                # Render image
                img = self.renderer.render(
                    msg, avatar_cache[msg.sender_id], image_cache
                )

                # Save
                filename = generate_filename(msg)
                save_path = output_path / filename
                img.save(str(save_path), "PNG")
                logger.info("  [%d/%d] Saved: %s", idx, result.total, filename)
                result.success += 1
            except Exception as exc:
                logger.exception(
                    "Error rendering message #%d (id=%s)", idx, msg.message_id
                )
                result.failed += 1
                result.errors.append((idx, str(exc)))

        logger.info(
            "Export finished: %d success, %d failed.",
            result.success,
            result.failed,
        )
        return result

    async def close(self) -> None:
        if self._downloader is not None:
            await self._downloader.close()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _collect_image_urls(messages: list[EssenceMessage]) -> dict[str, str]:
        """Return a ``{file_id: url}`` map of all images across *messages*."""
        url_map: dict[str, str] = {}
        for msg in messages:
            for seg in msg.message_content or []:
                if isinstance(seg, dict) and seg.get("type") == "image":
                    data = seg.get("data", {}) or {}
                    file_id = data.get("file", "")
                    url = data.get("url", "")
                    if url and file_id:
                        url_map[file_id] = url
        return url_map
