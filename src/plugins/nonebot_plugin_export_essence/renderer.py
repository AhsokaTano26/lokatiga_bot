"""Image renderer for essence messages.

Produces dark-theme chat screenshots reminiscent of QQ's night mode.
"""

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Optional

from nonebot.log import logger
from PIL import Image, ImageDraw, ImageFont

from .config import ExportConfig
from .models import EssenceMessage

# ---------------------------------------------------------------------------
# Font candidates - tried in order
# ---------------------------------------------------------------------------
_CJK_FONT_CANDIDATES: list[str] = [
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    # Windows
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simsun.ttc",
    # Linux (common paths)
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
]

# ---------------------------------------------------------------------------
# Internal block types
# ---------------------------------------------------------------------------


@dataclass
class TextLine:
    """A single renderable text line with pre-computed width."""

    text: str
    width: float


@dataclass
class ContentBlock:
    """A renderable block within a message."""

    lines: list[TextLine] = field(default_factory=list)
    image: Optional[Image.Image] = None
    placeholder: Optional[str] = None
    height: float = 0


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------


class DarkRenderer:
    """Renders a single essence message as a dark-theme chat card.

    All dimensions are specified at 1x but internally multiplied by
    ``config.scale``.  The output image is at the scaled resolution
    (Retina / 2x) so it appears crisp on modern displays.
    """

    # Colour palette (dark theme)
    BG = (30, 30, 30, 255)
    NAME = (255, 255, 255, 255)
    TIME = (150, 150, 150, 255)
    TEXT = (230, 230, 230, 255)
    AT = (80, 160, 255, 255)
    SEPARATOR = (50, 50, 50, 255)
    PLACEHOLDER = (120, 120, 120, 255)
    REPLY_BG = (45, 45, 45, 255)
    DEFAULT_AVATAR_BG = (80, 80, 80, 255)

    def __init__(self, config: ExportConfig) -> None:
        self.cfg = config
        self.s = config.scale  # shorthand for readability

        self._load_fonts()
        self._pilmoji_available = self._check_pilmoji()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def render(
        self,
        message: EssenceMessage,
        avatar_data: Optional[bytes],
        image_cache: dict[str, bytes],
    ) -> Image.Image:
        """Render one essence message to a Pillow image."""
        # fonts
        tf = self._fonts["text"]
        nf = self._fonts["name"]
        tif = self._fonts["time"]

        # scaled base dimensions
        W = self.cfg.image_width * self.s
        Ps = self.cfg.padding * self.s
        As = self.cfg.avatar_size * self.s
        GAP = 10 * self.s
        CONTENT_W = W - 2 * Ps  # full-width content area
        IMAGE_MAX_W = min(CONTENT_W, self.cfg.max_image_width * self.s)

        # line heights
        text_lh = (
            tf.font.height
            if hasattr(tf, "font") and hasattr(tf.font, "height")
            else self._line_height(tf)
        )
        name_lh = (
            nf.font.height
            if hasattr(nf, "font") and hasattr(nf.font, "height")
            else self._line_height(nf)
        )
        time_lh = (
            tif.font.height
            if hasattr(tif, "font") and hasattr(tif.font, "height")
            else self._line_height(tif)
        )

        # ---------- parse & measure content ----------
        blocks = self._parse_content(message, image_cache, tf, CONTENT_W, IMAGE_MAX_W)
        content_h = sum(b.height for b in blocks) if blocks else text_lh + 4 * self.s

        # ---------- header height ----------
        header_h = max(As, name_lh + 4 * self.s + time_lh)

        # ---------- total image height ----------
        total_h = Ps + header_h + GAP + content_h + Ps

        # ---------- create canvas ----------
        img = Image.new("RGBA", (W, int(total_h)), self.BG)
        draw = ImageDraw.Draw(img)

        # ---------- pilmoji context ----------
        pilmoji_ctx = None
        emoji_drawer = None
        if self._pilmoji_available:
            import pilmoji  # type: ignore[import-untyped]

            pilmoji_ctx = pilmoji.Pilmoji(img)
            emoji_drawer = pilmoji_ctx.text
        else:
            emoji_drawer = draw.text

        try:
            # --- header: avatar ---
            avatar_img = self._make_avatar(avatar_data, As)
            img.paste(avatar_img, (Ps, Ps), avatar_img)

            # --- header: name ---
            name_x = Ps + As + 10 * self.s
            emoji_drawer((name_x, Ps), message.sender_nick, font=nf, fill=self.NAME)

            # --- header: time line ---
            operator = message.operator_nick or str(message.operator_id)
            time_text = (
                f"{message.short_time_str} 发送 · "
                f"{message.short_set_time_str} 由 {operator} 设为精华"
            )
            time_y = Ps + name_lh + 4 * self.s
            emoji_drawer((name_x, time_y), time_text, font=tif, fill=self.TIME)

            # --- content ---
            cy = int(Ps + header_h + GAP)
            for block in blocks:
                if block.image is not None:
                    # centre the image horizontally
                    ix = Ps + (CONTENT_W - block.image.width) // 2
                    img.paste(block.image, (int(ix), int(cy)), block.image)
                    cy += int(block.height)
                elif block.placeholder is not None:
                    emoji_drawer(
                        (Ps, cy),
                        block.placeholder,
                        font=tf,
                        fill=self.PLACEHOLDER,
                    )
                    cy += int(block.height)
                else:
                    for tl in block.lines:
                        emoji_drawer((Ps, cy), tl.text, font=tf, fill=self.TEXT)
                        cy += int(text_lh + 2 * self.s)

        finally:
            if pilmoji_ctx is not None:
                pilmoji_ctx.close()

        return img

    # ------------------------------------------------------------------
    # Content parsing
    # ------------------------------------------------------------------

    def _parse_content(
        self,
        msg: EssenceMessage,
        image_cache: dict[str, bytes],
        font: ImageFont.FreeTypeFont,
        max_w: int,
        image_max_w: int,
    ) -> list[ContentBlock]:
        """Convert a message's segment array into a list of ContentBlocks.

        Each ``ContentBlock`` holds either rendered text lines, an
        embedded image, or a placeholder string.
        """
        blocks: list[ContentBlock] = []
        # Accumulate consecutive plain text segments — they get merged.
        pending_text: list[str] = []

        def _flush_text() -> None:
            if not pending_text:
                return
            full = "".join(pending_text)
            if full.strip():
                lines = self._wrap_text(full, font, max_w)
                b = ContentBlock()
                b.lines = lines
                b.height = len(lines) * (self._line_height(font) + 2 * self.s)
                blocks.append(b)
            pending_text.clear()

        segments = msg.message_content
        if isinstance(segments, str):
            # CQ-code string — display as plain text
            pending_text.append(segments)
            _flush_text()
            return blocks

        if not isinstance(segments, list):
            return blocks

        for seg in segments:
            if not isinstance(seg, dict):
                continue
            seg_type = seg.get("type", "")
            seg_data = seg.get("data", {}) or {}

            if seg_type == "text":
                text = (
                    (seg_data.get("text") or "")
                    .replace("\r\n", "\n")
                    .replace("\r", "\n")
                )
                # Replace CQ-code-like fragments that might leak through
                pending_text.append(text)

            elif seg_type == "at":
                _flush_text()
                qq = seg_data.get("qq", "")
                name = seg_data.get("name", "")
                display = name or f"@{qq}"
                at_text = f"@{display} "
                lines = self._wrap_text(at_text, font, max_w)
                b = ContentBlock()
                b.lines = lines
                b.height = len(lines) * (self._line_height(font) + 2 * self.s)
                blocks.append(b)

            elif seg_type == "face":
                _flush_text()
                blocks.append(
                    ContentBlock(
                        lines=[TextLine(text="[QQ表情]", width=0)],
                        height=self._line_height(font) + 2 * self.s,
                    )
                )

            elif seg_type == "image":
                _flush_text()
                file_id = seg_data.get("file", "")
                url = seg_data.get("url", "")
                img_data = image_cache.get(file_id) or image_cache.get(url)
                if img_data and url:
                    try:
                        pil_img = Image.open(BytesIO(img_data)).convert("RGBA")
                        pil_img = self._scale_image(pil_img, image_max_w)
                        b = ContentBlock()
                        b.image = pil_img
                        b.height = pil_img.height + 10 * self.s
                        blocks.append(b)
                    except Exception:
                        blocks.append(
                            ContentBlock(
                                placeholder="[图片]",
                                height=self._line_height(font) + 2 * self.s,
                            )
                        )
                else:
                    blocks.append(
                        ContentBlock(
                            placeholder="[图片]",
                            height=self._line_height(font) + 2 * self.s,
                        )
                    )

            elif seg_type == "reply":
                _flush_text()
                # Show a minimal reply indicator
                blocks.append(
                    ContentBlock(
                        lines=[TextLine(text="[回复消息]", width=0)],
                        height=self._line_height(font) + 2 * self.s,
                    )
                )

            elif seg_type == "forward":
                _flush_text()
                blocks.append(
                    ContentBlock(
                        placeholder="[转发消息]",
                        height=self._line_height(font) + 2 * self.s,
                    )
                )

            else:
                # Any unsupported type — show a placeholder
                pending_text.append(f"[{seg_type}]")

        _flush_text()
        return blocks or [
            ContentBlock(
                placeholder="[不支持的消息类型]",
                height=self._line_height(font) + 2 * self.s,
            )
        ]

    # ------------------------------------------------------------------
    # Font loading
    # ------------------------------------------------------------------

    def _load_fonts(self) -> dict[str, ImageFont.FreeTypeFont]:
        sizes = {
            "text": self.cfg.font_size,
            "name": 16,
            "time": 12,
            "placeholder": self.cfg.font_size,
        }
        fonts: dict[str, ImageFont.FreeTypeFont] = {}
        base = self._find_font(64)  # load at arbitrary size, scale later
        for key, pt in sizes.items():
            fonts[key] = (
                self._find_font(pt * self.s) if base else ImageFont.load_default()
            )
        self._fonts = fonts
        return fonts

    def _find_font(self, size: int) -> Optional[ImageFont.FreeTypeFont]:
        """Locate a TTF/OTC font that supports CJK, or fall back to default."""
        if self.cfg.font_path and Path(self.cfg.font_path).is_file():
            try:
                return ImageFont.truetype(self.cfg.font_path, size, encoding="unic")
            except Exception as exc:
                logger.warning("Custom font %s failed: %s", self.cfg.font_path, exc)

        for path in _CJK_FONT_CANDIDATES:
            if Path(path).is_file():
                try:
                    return ImageFont.truetype(path, size, encoding="unic")
                except Exception:
                    continue
        return None

    @staticmethod
    def _check_pilmoji() -> bool:
        try:
            __import__("pilmoji")
            return True
        except ImportError:
            return False

    # ------------------------------------------------------------------
    # Text helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _line_height(font: ImageFont.FreeTypeFont) -> int:
        """Return an approximate line height for the given font."""
        try:
            ascent, descent = font.getmetrics()
            return ascent + descent
        except Exception:
            try:
                bbox = font.getbbox("Ay国")
                return (bbox[3] - bbox[1]) if bbox else font.size
            except Exception:
                return font.size

    def _wrap_text(
        self,
        text: str,
        font: ImageFont.FreeTypeFont,
        max_w: int,
    ) -> list[TextLine]:
        """Wrap *text* so that each line fits within *max_w* pixels."""
        if not text:
            return [TextLine(text="", width=0)]

        lines: list[TextLine] = []
        # Split on explicit newlines first
        for paragraph in text.split("\n"):
            if paragraph == "":
                lines.append(TextLine(text="", width=0))
                continue

            current = ""
            for char in paragraph:
                test = current + char
                # Quick temporary draw-less measurement:
                w = self._text_width(font, test)
                if w <= max_w:
                    current = test
                else:
                    lines.append(TextLine(text=current, width=w))
                    current = char

            if current:
                w = self._text_width(font, current)
                lines.append(TextLine(text=current, width=w))

        return lines

    def _text_width(self, font: ImageFont.FreeTypeFont, text: str) -> float:
        """Return pixel width of *text* rendered in *font*."""
        try:
            return font.getlength(text)
        except Exception:
            bbox = font.getbbox(text)
            return (bbox[2] - bbox[0]) if bbox else font.size * len(text)

    # ------------------------------------------------------------------
    # Image helpers
    # ------------------------------------------------------------------

    def _make_avatar(self, data: Optional[bytes], size: int) -> Image.Image:
        """Create a circular avatar image.

        If *data* is ``None`` or fails to decode, a default gray
        circle is returned.
        """
        if data:
            try:
                avatar = Image.open(BytesIO(data)).convert("RGBA")
                avatar = avatar.resize((size, size), Image.LANCZOS)
            except Exception:
                avatar = self._default_avatar(size)
        else:
            avatar = self._default_avatar(size)

        # Make it circular via a mask
        mask = Image.new("L", (size, size), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, size, size), fill=255)

        result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        result.paste(avatar, (0, 0), mask)
        return result

    def _default_avatar(self, size: int) -> Image.Image:
        """Return a solid gray circle as fallback avatar."""
        return Image.new("RGBA", (size, size), self.DEFAULT_AVATAR_BG)

    def _scale_image(self, img: Image.Image, max_w: int) -> Image.Image:
        """Scale *img* to fit within *max_w* while preserving aspect ratio."""
        w, h = img.size
        if w > max_w:
            ratio = max_w / w
            new_w = max_w
            new_h = int(h * ratio)
            return img.resize((new_w, new_h), Image.LANCZOS)
        return img
