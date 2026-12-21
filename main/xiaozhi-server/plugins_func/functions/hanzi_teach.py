"""汉字教学插件：查本地字库 → 触发设备笔顺 → 直接播讲解稿。

关键点：返回 Action.RESPONSE，讲解稿不再经过第二次大模型，省掉一轮 LLM
（约 3 秒）；文案来自模板，固定不变，才能让 TTS 音频缓存命中。
"""

import asyncio
import json

from config.logger import setup_logging
from plugins_func.register import (
    register_function,
    ToolType,
    ActionResponse,
    Action,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

DEVICE_TOOL = "self.hanzi.teach"

hanzi_teach_function_desc = {
    "type": "function",
    "function": {
        "name": "hanzi_teach",
        "description": (
            "教孩子认字写字：讲读音、笔画、结构、意思和组词，并在设备屏幕上播放笔顺动画。"
            "当用户问某个字怎么写、笔顺是什么、什么意思、怎么组词，或说“教我写X”“学X字”时调用。"
            "只传一个汉字，不要传词语或整句。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "character": {
                    "type": "string",
                    "description": "要教的单个汉字，例如：行、永、学",
                },
            },
            "required": ["character"],
        },
    },
}


def _extract_char(text: str) -> str:
    """从参数里取出一个汉字；模型偶尔会传词组，取第一个汉字。"""
    for ch in text or "":
        if "\u4e00" <= ch <= "\u9fff":
            return ch
    return ""


def _push_to_device(conn: "ConnectionHandler", char: str):
    """把笔顺动画推到设备上，不等待结果，避免拖慢语音。"""
    mcp_client = getattr(conn, "mcp_client", None)
    loop = getattr(conn, "loop", None)
    if not mcp_client or loop is None:
        return

    async def _run():
        try:
            if not await mcp_client.is_ready() or not mcp_client.has_tool(DEVICE_TOOL):
                logger.bind(tag=TAG).info(f"设备不支持 {DEVICE_TOOL}，跳过笔顺动画")
                return
            await asyncio.wait_for(
                _call_device(conn, mcp_client, char), timeout=10
            )
        except Exception as e:
            logger.bind(tag=TAG).warning(f"推送笔顺失败: {e}")

    asyncio.run_coroutine_threadsafe(_run(), loop)


async def _call_device(conn, mcp_client, char):
    from core.providers.tools.device_mcp.mcp_handler import call_mcp_tool

    return await call_mcp_tool(
        conn, mcp_client, DEVICE_TOOL, json.dumps({"character": char}, ensure_ascii=False), timeout=8
    )


@register_function("hanzi_teach", hanzi_teach_function_desc, ToolType.SYSTEM_CTL)
async def hanzi_teach(conn: "ConnectionHandler", character: str = ""):
    char = _extract_char(character)
    if not char:
        return ActionResponse(
            action=Action.RESPONSE,
            response="你想学哪个字呀？说一个字，我教你写。",
        )

    try:
        from core.hanzi.store import get_store
        from core.hanzi.script import get_script

        store = get_store()
        entry = store.get(char)
        if entry is None:
            return ActionResponse(
                action=Action.RESPONSE,
                response=f"「{char}」这个字我还没学会，换一个字试试吧。",
            )
        text = get_script(store, char)
    except Exception as e:
        logger.bind(tag=TAG).error(f"汉字库查询失败: {e}")
        return ActionResponse(
            action=Action.RESPONSE,
            response="字典暂时没打开，等一下再问我吧。",
        )

    if not text:
        return ActionResponse(
            action=Action.RESPONSE,
            response=f"「{char}」这个字我还没学会，换一个字试试吧。",
        )

    _push_to_device(conn, char)
    return ActionResponse(action=Action.RESPONSE, result=text, response=text)
