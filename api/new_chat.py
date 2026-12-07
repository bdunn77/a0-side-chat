"""Clear Side Chat and start its single fresh ongoing conversation."""

from agent import AgentContext
from helpers.api import ApiHandler, Request, Response
from usr.plugins.side_chat.helpers.side_chat import SideChatStore


class NewChat(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict | Response:
        source_id = str(input.get("source_context") or "").strip()
        source = AgentContext.get(source_id) if source_id else None
        return SideChatStore.payload(SideChatStore.new_chat(source))
