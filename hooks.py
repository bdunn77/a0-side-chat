"""Side Chat lifecycle hooks.

Side Chat has no install-time dependencies and no external services. The hooks
exist so the plugin survives Agent Zero updates and leaves nothing behind on
removal.
"""


def install():
    """Migrate pre-1.2.1 pinned-preset state out of the plugin directory.

    Older builds stored the pinned model preset at
    ``usr/plugins/side_chat/state/preset.json``. That file lives inside the
    plugin directory, which is replaced on update, so the value is moved to the
    durable plugin-data location. Safe to rerun.
    """
    try:
        import json

        from helpers import files
        from usr.plugins.side_chat.helpers.side_chat import _pinned_preset_path

        new_path = _pinned_preset_path()
        old_path = files.get_abs_path(
            "usr", "plugins", "side_chat", "state", "preset.json"
        )
        if files.exists(new_path) or not files.exists(old_path):
            return None

        stored = json.loads(files.read_file(old_path)) or {}
        name = str(stored.get("preset_name") or "").strip()
        if name:
            import os

            os.makedirs(os.path.dirname(new_path), exist_ok=True)
            files.write_file(new_path, json.dumps({"preset_name": name}))
    except Exception:
        # A failed migration must never block installation.
        pass
    return None


def pre_update():
    """Nothing to stop: no plugin-owned processes or registrations.

    Durable user state lives outside the plugin directory, so an update cannot
    drop the pinned preset.
    """
    return None


def uninstall():
    """Drop the ephemeral context and the plugin-owned durable state file."""
    from usr.plugins.side_chat.helpers.side_chat import SideChatStore

    SideChatStore.clear()
    SideChatStore.reset_pinned_preset()
