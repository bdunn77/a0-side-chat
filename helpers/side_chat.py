"""Ephemeral Side Chat context management.

Side Chat deliberately uses a BACKGROUND context: Agent Zero excludes these
contexts from chat snapshots and persistence, so quick side conversations never
appear in the sidebar and never create ``usr/chats/<id>/chat.json`` files.

Durability notes
----------------
* The lean profile ships *inside* the plugin (``agents/side-chat``). Agent Zero
  resolves plugin ``agents/<profile>`` paths after ``usr/agents/<profile>``, so a
  user who keeps their own copy keeps overriding the bundled one.
* A user preference (the pinned model preset) is stored under
  ``usr/plugins_data/side_chat/`` because the plugin directory itself is
  replaced on update.
"""

from __future__ import annotations

from typing import Any

from agent import AgentContext, AgentContextType
from initialize import initialize_agent

SIDE_CHAT_DATA_KEY = "side_chat"
SOURCE_CONTEXT_DATA_KEY = "side_chat_source"
PRESET_DATA_KEY = "side_chat_presets"

# Side Chat runs on its own deliberately lean agent profile so every turn does
# not rebuild the main agent's full system prompt, tool schemas, behavior rules
# and prompt includes. The active chat's MODEL is still inherited.
SIDE_CHAT_PROFILE = "side-chat"

# Used only when the lean profile cannot be found at all. Agent Zero accepts an
# unknown profile name silently and then builds an agent with an EMPTY system
# prompt, so a missing profile must never be requested blindly.
FALLBACK_PROFILE = "default"

# A preset the user picked explicitly in Side Chat. Side Chat is ephemeral, so
# this never writes into the main chat's configuration; it is stored in a small
# plugin-owned state file so the choice survives a server restart AND a plugin
# update (the plugin directory itself is replaced on update).
_pinned_preset: str = ""
_PINNED_LOADED = False
_resolved_profile: str = ""


def _pinned_preset_path() -> str:
    """Durable state location that survives plugin updates and uninstalls.

    Deliberately outside ``usr/plugins/side_chat``: that directory is swapped
    on update, and Agent Zero's plugin deletion sweeps plugin-owned asset paths.
    """
    from helpers import files

    return files.get_abs_path("usr", "plugins_data", "side_chat", "preset.json")


def _resolve_run_profile() -> str:
    """Return the lean profile name, or a safe fallback when unavailable.

    Checked on the filesystem on purpose: building the agent first to ask it
    whether its prompt resolved is circular, and an unknown profile yields an
    empty prompt instead of raising.
    """
    global _resolved_profile
    if _resolved_profile:
        return _resolved_profile

    name = SIDE_CHAT_PROFILE
    try:
        from helpers import files, plugins

        candidates: list[str] = list(plugins.get_enabled_plugin_paths(None, "agents", name))
        candidates.append(files.get_abs_path("agents", name))
        candidates.append(files.get_abs_path("usr", "agents", name))
        for path in candidates:
            if files.exists(files.get_abs_path(path, "agent.yaml")) or files.exists(
                files.get_abs_path(path, "prompts")
            ):
                _resolved_profile = name
                return _resolved_profile
    except Exception:
        pass

    _resolved_profile = FALLBACK_PROFILE
    return _resolved_profile


def _load_pinned_preset() -> str:
    """Read the remembered preset once, and drop it if it no longer exists."""
    global _pinned_preset, _PINNED_LOADED
    if _PINNED_LOADED:
        return _pinned_preset
    _PINNED_LOADED = True
    try:
        import json
        from helpers import files

        path = _pinned_preset_path()
        if files.exists(path):
            stored = json.loads(files.read_file(path)) or {}
            name = str(stored.get("preset_name") or "").strip()
            if name:
                try:
                    from plugins._model_config.helpers import model_config

                    preset = model_config.resolve_preset(name)
                    name = str((preset or {}).get("name") or "") if preset else ""
                except Exception:
                    pass
            _pinned_preset = name
    except Exception:
        _pinned_preset = ""
    return _pinned_preset


def _save_pinned_preset(name: str) -> str:
    """Persist the remembered preset; empty means "inherit from the chat"."""
    global _pinned_preset, _PINNED_LOADED
    _pinned_preset = str(name or "").strip()
    _PINNED_LOADED = True
    try:
        import json
        import os
        from helpers import files

        path = _pinned_preset_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        files.write_file(path, json.dumps({"preset_name": _pinned_preset}))
    except Exception:
        pass
    return _pinned_preset


def _effective_model_preset(agent: Any) -> str:
    """Best-effort display of the model preset the current chat is using."""
    try:
        from plugins._model_config.helpers import model_config

        return str(model_config.get_effective_preset_name(agent) or "")
    except Exception:
        return ""


def _effective_model_override(source: AgentContext) -> dict[str, Any] | None:
    """Reproduce the source chat's *effective* model, not just its override.

    ``chat_model_override`` only holds a preset the user picked explicitly in
    that chat. When the model comes from project or profile settings the value
    is empty, and copying it verbatim would drop Side Chat back to the default
    provider. The effective preset is therefore resolved here and reused.
    """
    raw = source.get_data("chat_model_override")
    if raw:
        return raw

    name = _effective_model_preset(source.agent0)
    try:
        from plugins._model_config.helpers import model_config
    except Exception:
        return {"preset_name": name} if name else None

    # Prefer the exact resolved config: a project-scoped preset cannot be
    # resolved by name once the project is deactivated, and a project preset
    # may legitimately share a name with a different global one.
    try:
        config = model_config.get_effective_config(source.agent0)
        preset = model_config.config_to_preset(
            config, name or model_config.DEFAULT_PRESET_NAME
        )
        if preset.get("chat"):
            return preset
    except Exception:
        pass

    return {"preset_name": name} if name else None


def capture_presets(source: AgentContext | None) -> dict[str, Any]:
    """Capture the settings that make Side Chat behave like the active chat.

    The model preset is whatever the user already has configured in their main
    Agent Zero chat, so no preset needs to ship with the plugin. The effective
    preset is used, so project- and profile-level model choices carry over too.
    """
    if source is None:
        return {
            "agent_profile": "",
            "project_name": "",
            "chat_model_override": None,
            "model_preset": "",
        }

    from helpers import projects

    agent_config = getattr(getattr(source, "agent0", None), "config", None)
    context_config = getattr(source, "config", None)
    profile = str(
        getattr(agent_config, "profile", "")
        or getattr(context_config, "profile", "")
        or ""
    )
    return {
        "agent_profile": profile,
        "run_profile": _resolve_run_profile(),
        "project_name": str(projects.get_context_project_name(source) or ""),
        "chat_model_override": _effective_model_override(source),
        "model_preset": _effective_model_preset(source.agent0),
    }


def _new_config(profile: str):
    return initialize_agent(
        override_settings={"agent_profile": profile} if profile else None
    )


def _profile_of(context: AgentContext) -> str:
    agent_config = getattr(getattr(context, "agent0", None), "config", None)
    context_config = getattr(context, "config", None)
    return str(
        getattr(agent_config, "profile", "")
        or getattr(context_config, "profile", "")
        or ""
    )


def apply_presets(context: AgentContext, presets: dict[str, Any]) -> None:
    """Apply the latest active-chat preset snapshot to the ongoing Side Chat.

    Model and project choices can change without destroying the conversation.
    A profile change updates the agent configuration in place so the single
    ongoing chat remains intact.
    """
    from helpers import projects

    # Runtime profile is the lean dedicated one, never the source chat profile.
    run_profile = str(presets.get("run_profile") or "").strip() or _resolve_run_profile()
    if run_profile != _profile_of(context):
        config = _new_config(run_profile)
        context.config = config
        context.agent0.config = config

    # The source project is remembered for display only. Activating it would
    # pull project prompts and project memory back into the fast lane.
    try:
        projects.deactivate_project(context.id, mark_dirty=False)
    except Exception:
        pass

    # A preset the user chose in Side Chat wins over the inherited one, so the
    # choice survives every session refresh instead of being overwritten.
    pinned = _load_pinned_preset()
    if pinned:
        context.set_data("chat_model_override", {"preset_name": pinned})
    else:
        context.set_data("chat_model_override", presets.get("chat_model_override"))
    context.set_data(PRESET_DATA_KEY, dict(presets))


def _new_context(presets: dict[str, Any], source_id: str = "") -> AgentContext:
    run_profile = str(presets.get("run_profile") or "").strip() or _resolve_run_profile()
    context = AgentContext(
        config=_new_config(run_profile),
        name="Side Chat",
        type=AgentContextType.BACKGROUND,
        data={
            SIDE_CHAT_DATA_KEY: True,
            SOURCE_CONTEXT_DATA_KEY: source_id,
            PRESET_DATA_KEY: dict(presets),
        },
    )
    apply_presets(context, presets)
    return context


def _public_presets(presets: dict[str, Any]) -> dict[str, str]:
    return {
        "agent_profile": str(presets.get("agent_profile") or ""),
        "project_name": str(presets.get("project_name") or ""),
        "model_preset": str(presets.get("model_preset") or ""),
    }


def _is_side_chat_context(context: AgentContext | None) -> bool:
    """Whether a live context is the Side Chat background context."""
    return bool(
        context is not None
        and context.type == AgentContextType.BACKGROUND
        and context.get_data(SIDE_CHAT_DATA_KEY)
    )


class SideChatStore:
    """Process-local registry for the single ongoing Side Chat context.

    The context id is a class attribute, so it does not survive a process
    restart. When that happens the old context is gone anyway; a stale id is
    dropped and a fresh context is created on the next open.
    """

    _context_id: str | None = None

    @classmethod
    def get(cls) -> AgentContext | None:
        if not cls._context_id:
            return None
        context = AgentContext.get(cls._context_id)
        if not _is_side_chat_context(context):
            cls._context_id = None
            return None
        return context

    @classmethod
    def get_or_create(cls, source: AgentContext | None) -> AgentContext:
        context = cls.get()
        if context is None:
            presets = capture_presets(source)
            context = _new_context(presets, source.id if source else "")
            cls._context_id = context.id
        elif source is not None:
            apply_presets(context, capture_presets(source))
        if source is not None:
            context.set_data(SOURCE_CONTEXT_DATA_KEY, source.id)
        return context

    @classmethod
    def clear(cls) -> None:
        """Discard the current ephemeral context without saving its history."""
        context = cls.get()
        cls._context_id = None
        if context is None:
            return
        context_id = context.id
        AgentContext.remove(context_id)
        try:
            from helpers import persist_chat

            persist_chat.remove_chat(context_id)
        except Exception:
            # The context is already gone; cleanup is best-effort.
            pass

    @classmethod
    def new_chat(cls, source: AgentContext | None) -> AgentContext:
        cls.clear()
        return cls.get_or_create(source)

    @staticmethod
    def pinned_preset() -> str:
        return _load_pinned_preset()

    @classmethod
    def set_pinned_preset(cls, name: str) -> str:
        """Remember a preset chosen in Side Chat and apply it immediately."""
        return _save_pinned_preset(name)

    @classmethod
    def apply_pinned_preset(cls, context: AgentContext | None = None) -> bool:
        """Write the pinned preset onto the live Side Chat context."""
        context = context if context is not None else cls.get()
        pinned = _load_pinned_preset()
        if context is None or not pinned:
            return False
        context.set_data("chat_model_override", {"preset_name": pinned})
        return True

    @classmethod
    def reset_pinned_preset(cls) -> None:
        """Forget the pinned preset and remove the durable state file."""
        global _pinned_preset, _PINNED_LOADED, _resolved_profile
        _pinned_preset = ""
        _PINNED_LOADED = True
        _resolved_profile = ""
        try:
            from helpers import files

            path = _pinned_preset_path()
            if files.exists(path):
                files.delete_file(path)
        except Exception:
            pass

    @staticmethod
    def payload(context: AgentContext) -> dict[str, Any]:
        presets = context.get_data(PRESET_DATA_KEY) or {}
        if not presets.get("agent_profile") and not presets.get("model_preset"):
            presets = {
                "agent_profile": _profile_of(context),
                "project_name": str(context.get_data("project") or ""),
                "chat_model_override": context.get_data("chat_model_override"),
                "model_preset": _effective_model_preset(context.agent0),
            }
            context.set_data(PRESET_DATA_KEY, presets)
        public = _public_presets(presets)
        # Report the preset actually in force (a pinned choice or a per-chat
        # override), so the window label matches the model really answering.
        effective = _effective_model_preset(context.agent0)
        if effective:
            public["model_preset"] = effective
        return {
            "ok": True,
            "context": context.id,
            "presets": public,
            "pinned_preset": _load_pinned_preset(),
            "running": context.is_running(),
            "log_guid": context.log.guid,
            "log_version": len(context.log.updates),
        }
