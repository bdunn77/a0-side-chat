"""List and select model presets for the ephemeral Side Chat context.

Presets are never shipped by this plugin: they are whatever the user already
saved in their own Agent Zero installation. ``plugins._model_config`` is a
bundled plugin, so every call into it is guarded and degrades to an empty list
instead of failing the panel when that plugin is disabled.
"""

from agent import AgentContext, AgentContextType
from helpers.api import ApiHandler, Request, Response
from usr.plugins.side_chat.helpers.side_chat import (
    SIDE_CHAT_DATA_KEY,
    SideChatStore,
    _public_presets,
)


def _model_config():
    """Return the model_config helper, or None when unavailable."""
    try:
        from plugins._model_config.helpers import model_config

        return model_config
    except Exception:
        return None


def _describe(preset: dict) -> dict:
    chat = preset.get("chat") if isinstance(preset.get("chat"), dict) else {}
    model = str(chat.get("model") or chat.get("name") or "").strip()
    provider = str(chat.get("provider") or "").strip()
    label = " · ".join(part for part in (provider, model) if part)
    return {
        "name": str(preset.get("name") or "").strip(),
        "model": model,
        "provider": provider,
        "label": label,
    }


class Presets(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict | Response:
        model_config = _model_config()
        if model_config is None:
            return {
                "ok": True,
                "presets": [],
                "selected": SideChatStore.pinned_preset(),
                "available": False,
            }

        action = str(input.get("action") or "list").strip().lower()

        if action == "list":
            try:
                presets = [_describe(p) for p in model_config.get_presets()]
            except Exception:
                presets = []
            presets = [p for p in presets if p["name"]]
            context = SideChatStore.get()
            selected = ""
            if context is not None:
                try:
                    selected = model_config.get_effective_preset_name(context.agent0)
                except Exception:
                    selected = ""
            if not selected:
                selected = (
                    SideChatStore.pinned_preset()
                    or str(getattr(model_config, "DEFAULT_PRESET_NAME", "") or "")
                )
            return {
                "ok": True,
                "presets": presets,
                "selected": selected,
                "available": True,
            }

        if action == "select":
            name = str(input.get("name") or "").strip()
            if not name:
                return Response(status=400, response="Missing preset name")
            try:
                preset = model_config.resolve_preset(name)
            except Exception:
                preset = None
            if not preset:
                return Response(status=404, response=f"Preset '{name}' not found")
            canonical = str(preset.get("name") or name)
            SideChatStore.set_pinned_preset(canonical)
            context = SideChatStore.get()
            applied = False
            if context is not None:
                applied = SideChatStore.apply_pinned_preset(context)
            return {
                "ok": True,
                "selected": canonical,
                "applied": applied,
            }

        if action == "reset":
            SideChatStore.reset_pinned_preset()
            return {"ok": True, "selected": "", "applied": False}

        return Response(status=400, response=f"Unknown action: {action}")
