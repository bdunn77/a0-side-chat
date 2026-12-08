# Side Chat

![Side Chat demo](docs/side-chat-demo.gif)

A second conversation surface that floats above Agent Zero, so you can ask a quick question without interrupting the chat you're working in.

> **Why it exists:** every scratch question normally costs you your place. Open a new chat and the sidebar fills up; send it in the current one and you lose the thread. Side Chat gives you one always-available lane that shares your model — and leaves no trace.

## What you get

- **A floating window, not another sidebar chat.** It sits on top of the app where you can drag it to a second monitor and keep working underneath.
- **Your model, already configured.** It uses the presets you've saved in Agent Zero. No new API key, no separate setup.
- **One rolling scratch conversation.** Not a chat manager. No folders, no naming, no history to clean up.
- **Nothing persisted.** Close it and it's gone. Your `usr/chats/` stays clean and the sidebar stays short.
- **Fast.** It runs on a deliberately lean agent profile — no memory recall, no prompt includes, no skill loading, four tools — so a quick question doesn't rebuild your whole main-agent prompt each turn.

## Install

Install **Side Chat** from the Plugin Hub, or copy this folder to `usr/plugins/side_chat` and reload the page. No dependencies to install, no settings to fill in.

## Using it

Click the **Side Chat** quick action in the sidebar (or pick it from the quick-actions menu). The window opens, and clicking the action again brings it back if you closed it.

| Action | How |
|---|---|
| Ask something | Type and press **Enter** |
| New conversation | **New chat** — the old one is discarded, never saved |
| Stop a reply | **Stop** |
| Change model | The preset picker in the window header |
| Follow new output | Scroll up to pause, click **Latest** or scroll back down to resume |

**Where it opens:** in the Agent Zero desktop app it becomes a real always-on-top OS window. In a normal browser it uses Picture-in-Picture, since that's the only way a page can float over other apps there. If the browser blocks it, allow pop-ups for the site — there is deliberately no hidden in-page fallback.

## How it works

| Piece | Behavior |
|---|---|
| Context | One ephemeral `BACKGROUND` context — excluded from the sidebar and from chat persistence |
| Model | Inherits the active chat's preset on open and on each send; a preset you pick inside the window sticks |
| Prompt | Lean `side-chat` profile: short role, no memory, no includes, tools limited to `response`, `code_execution_tool`, `text_editor`, `search_engine` |
| Storage | Conversation lives in memory only; the sole saved preference is your pinned preset |

**The lean profile ships with the plugin** at `agents/side-chat/`. Agent Zero checks `usr/agents/side-chat/` first, so if you copy the folder there and edit it, your version wins and survives plugin updates. If the profile is somehow missing altogether, the plugin falls back to `default` rather than running with an empty prompt.

## Files it touches

- `usr/plugins_data/side_chat/preset.json` — the one preset you picked inside the window. Stored outside the plugin directory so updates keep it.
- `localStorage['sideChat.panelState']` — window size and open/minimized state.

Uninstalling removes the ephemeral context and that preset file. Nothing else is created, and no existing chat is modified.

## Requirements

Agent Zero with the bundled `_model_config` plugin (ships with the default install). If it's disabled, Side Chat still works but shows no preset choices.

## Notes

- **Recovers from a stale window.** If the server restarts, an open Side Chat reports that its context is gone and starts a fresh one on the next message.
- **No `page-head` extension, on purpose.** That extension point can leave a 114 px placeholder in the layout, which pushes the message composer below the viewport on a `100vh` layout. The panel is mounted from `initFw_end` instead.

## License

MIT — see [LICENSE](LICENSE).
