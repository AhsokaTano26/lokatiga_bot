"""Async downloader for avatars and message images."""

from typing import Any, ClassVar, Optional

import httpx
from nonebot.log import logger
from typing_extensions import Self


class Downloader:
    """Asynchronously downloads avatars and embedded images.

    Usage as a context manager::

        async with Downloader() as dl:
            data = await dl.download_avatar(123456)
    """

    AVATAR_URL = "https://q1.qlogo.cn/g?b=qq&nk={qq}&s=640"

    _HEADERS: ClassVar[dict[str, str]] = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
    }

    def __init__(self, timeout: int = 30) -> None:
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            follow_redirects=True,
            headers=self._HEADERS,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: Any) -> None:  # noqa: PYI036
        await self.close()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def download_avatar(self, qq: int) -> Optional[bytes]:
        """Download a QQ avatar as raw PNG/JPEG bytes.

        Returns ``None`` on failure.
        """
        url = self.AVATAR_URL.format(qq=qq)
        logger.debug("Downloading avatar: %s", url)
        return await self._fetch(url)

    async def download_image(self, url: str) -> Optional[bytes]:
        """Download an arbitrary image.

        Returns ``None`` on failure.
        """
        logger.debug("Downloading image: %s", url)
        return await self._fetch(url)

    async def close(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _fetch(self, url: str) -> Optional[bytes]:
        try:
            resp = await self._client.get(url)
            resp.raise_for_status()
            return resp.content
        except Exception as exc:
            logger.warning("Download failed: %s (%s)", url, exc)
            return None
