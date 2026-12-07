"""Create or refresh the ephemeral Side Chat session."""

from agent import AgentContext
from helpers.api import ApiHandler, Request, Response
from usr.plugins.side_chat.helpers.side_chat import SideChatStore


class Session(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict | Response:
        source_id = str(input.get("source_context") or "").strip()
        source = AgentContext.get(source_id) if source_id else None
        return SideChatStore.payload(SideChatStore.get_or_create(source))
