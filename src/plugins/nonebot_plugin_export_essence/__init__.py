"""nonebot-plugin-export-essence

Export QQ group essence (pinned) messages and render each as a
dark-theme chat-screenshot image.

Usage::

    /export_essence 123456789
"""

from nonebot.plugin import PluginMetadata

from .config import ExportConfig

__plugin_meta__ = PluginMetadata(
    name="精华消息导出",
    description="导出QQ群精华消息并渲染为深色聊天截图",
    usage="/export_essence 群号",
    type="application",
    homepage="https://github.com/user/lokatiga_bot",
    config=ExportConfig,
    supported_adapters={"nonebot.adapters.onebot.v11"},
)

# Ensure the command module is loaded so the matcher is registered.
from . import command  # noqa: F401
