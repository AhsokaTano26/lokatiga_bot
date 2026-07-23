"""Command handler for the essence message export feature."""

from nonebot import on_command
from nonebot.adapters.onebot.v11 import Bot, Message
from nonebot.log import logger
from nonebot.matcher import Matcher
from nonebot.params import CommandArg

from .config import ExportConfig
from .exporter import Exporter
from .models import ExportResult

# ---------------------------------------------------------------------------
# Command: /export_essence <group_id>
# ---------------------------------------------------------------------------

export_cmd = on_command(
    "export_essence",
    priority=10,
    block=True,
)


@export_cmd.handle()
async def handle_export_essence(
    bot: Bot,
    matcher: Matcher,
    arg: Message = CommandArg(),
) -> None:
    """Handle the */export_essence* command."""
    group_id_str = arg.extract_plain_text().strip()
    if not group_id_str or not group_id_str.isdigit():
        await matcher.finish("请提供有效的群号。\n用法: /export_essence 123456789")

    group_id = int(group_id_str)
    await matcher.send("开始获取精华消息……")

    config = ExportConfig()
    exporter = Exporter(bot, config)
    try:
        result = await exporter.run(group_id)
    except Exception as e:
        logger.exception("Export failed unexpectedly")
        await matcher.finish(f"导出失败：{e}")
    finally:
        await exporter.close()

    response = _format_result(result, config.output_dir)
    await matcher.finish(response)


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def _format_result(result: ExportResult, output_dir: str) -> str:
    """Format the export summary into a user-facing message."""
    lines = [
        f"共发现 {result.total} 条精华消息。",
        "",
    ]

    if result.total > 0:
        lines.append("开始生成图片……")

    lines.append("")
    lines.append(f"成功：{result.success}")
    lines.append(f"失败：{result.failed}")

    if result.errors:
        lines.append("")
        lines.append("错误详情：")
        for idx, err in result.errors[:5]:
            lines.append(f"  #{idx}: {err}")
        if len(result.errors) > 5:
            lines.append(f"  ……以及 {len(result.errors) - 5} 条其它错误")

    lines.append("")
    lines.append(f"导出完成。\n输出目录：{output_dir}/")

    return "\n".join(lines)
