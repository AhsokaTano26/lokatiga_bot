"""Configuration for the essence message export plugin."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ExportConfig:
    """Configuration options.

    All dimension values are at 1x scale — the renderer multiplies
    them by ``scale`` internally for Retina-quality output.
    """

    #: Output directory (relative to bot working directory).
    output_dir: str = "output"

    #: Background color in hex (e.g. "#1E1E1E").
    background_color: str = "#1E1E1E"

    #: Explicit path to a TTF/OTC font file. Leave as None for auto-detect.
    font_path: Optional[str] = None

    #: Font size for message body text (1x).
    font_size: int = 17

    #: Image width in pixels (1x).
    image_width: int = 600

    #: Avatar size in pixels (1x).
    avatar_size: int = 48

    #: Inner padding in pixels (1x).
    padding: int = 20

    #: Maximum embedded image width in pixels (1x).
    max_image_width: int = 400

    #: Scale factor (2 = Retina). Change to 1 for non-Retina output.
    scale: int = 2
