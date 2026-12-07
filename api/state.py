"""Lightweight incremental state for the ephemeral Side Chat context."""

from agent import AgentContext, AgentContextType
from helpers.api import ApiHandler, Request, Response
from usr.plugins.side_chat.helpers.side_chat import (
    PRESET_DATA_KEY,
    SIDE_CHAT_DATA_KEY,
    _public_presets,
)


class State(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict | Response:
        context_id = str(input.get("context") or "").strip()
        context = AgentContext.get(context_id) if context_id else None
        if (
            context is None
            or context.type != AgentContextType.BACKGROUND
            or not context.get_data(SIDE_CHAT_DATA_KEY)
        ):
            return {"ok": True, "stale": True}

        try:
            log_from = max(0, int(input.get("log_from") or 0))
        except (TypeError, ValueError):
            log_from = 0

        output = context.log.output(start=log_from)
        return {
            "ok": True,
            "stale": False,
            "context": context.id,
            "logs": output.items,
            "log_guid": context.log.guid,
            "log_version": output.end,
            "running": context.is_running(),
            "progress": context.log.progress,
            "presets": _public_presets(context.get_data(PRESET_DATA_KEY) or {}),
        }
