# Side Chat

A lightweight, single-conversation AI side panel for Agent Zero.

## What it does

- Opens from the sidebar quick action (**Side Chat**) or the same entry in the quick-actions menu. There is no separate bottom-right floating launcher; it was removed as a duplicate entry point.
- **There is exactly one Side Chat UI: the floating window.** There is no separate in-app "docked" panel — the floating window already has full feature parity (new chat, stop, presets, jump-to-latest, markdown) and is more convenient, so it is the only chat surface the plugin renders.
- Inside the Agent Zero desktop app (Electron shell) it opens as a separate, always-on-top OS window: the shell turns the `a0_float=1` request into its own `BrowserWindow` instead of navigating the app view in place. Drag it to another monitor, resize it, and keep chatting in the main window.
- In a regular desktop browser (Chrome, Edge, Brave) it opens as an always-on-top Picture-in-Picture window instead, because that is the only way a page can float above other apps there.
- The sidebar quick action is the entry point: it opens the floating window, and focuses it again if it is already open.
- Close the floating window to hide Side Chat; click the sidebar quick action to bring it back. If the browser blocks the pop-up, Side Chat tells you to allow pop-ups for the site — there is no silent in-app fallback. Browsers need a secure origin (HTTPS or localhost); the desktop shell does not.
- Scrolling up pauses automatic follow. Scroll back to the bottom or click **Latest** to resume.
- **Model presets are your own.** The panel lists and uses the presets you already saved in Agent Zero; the plugin ships none. It mirrors the active chat's preset when it opens and on each send, and you can pick a different one inside the panel if you want that lane on another model.
- Uses an ephemeral `BACKGROUND` agent context. It is excluded from the chat sidebar and Agent Zero's chat persistence.
- **New chat** discards the current Side Chat context and starts fresh; the old conversation is not saved.

## The lean profile ships with the plugin

Side Chat runs on its own `side-chat` agent profile so a quick question does not rebuild your main agent's full system prompt, tool schemas, behavior rules and prompt includes.

The profile lives at `agents/side-chat/` **inside this plugin**:

- `agent.yaml` and `prompts/` define the short role and specialization.
- `plugins/_memory`, `plugins/_promptinclude`, `plugins/_skills` and `plugins/_tool_access` opt out of memory recall, prompt includes and skills, and restrict tools to four.

Agent Zero resolves `usr/agents/<profile>/` **before** plugin-shipped profiles. If you want to customize the lean lane, copy `agents/side-chat/` to `usr/agents/side-chat/` and edit your copy — your version wins and survives plugin updates. If the profile cannot be found at all, the plugin falls back to the `default` profile rather than silently running with an empty system prompt.

## Dependencies

- `_model_config` (bundled) for the preset list. If it is disabled, the panel still works and simply shows no preset choices.

## Data and cleanup

- The only persistent browser state is local panel geometry/open/minimized state in `localStorage` (`sideChat.panelState`).
- The one server-side preference — a preset you explicitly picked inside Side Chat — is stored at `usr/plugins_data/side_chat/preset.json`, deliberately **outside** the plugin directory so plugin updates and reinstalls keep it.
- The conversation itself is process-local and never written to disk.
- Uninstalling removes the ephemeral context and that one state file; nothing else is touched.

## Do not add a `page-head` extension

This plugin deliberately ships no `extensions/webui/page-head/` file. Agent Zero's `x-component` loader can only rewrite `import X from "…"` in inline module scripts; a bare `import "…"` (the form the plugin asset pipeline can emit) throws inside the blob module, so the component never mounts and its `<div class="loading">` placeholder — 50 px plus 32 px margins — stays in the document flow. That 114 px shifts the whole app down, and because the layout is `100vh` tall the chat composer ends up below the viewport (the main chat box "disappears"). The store is created by `store.init()` in `extensions/webui/initFw_end/side-chat-launch.js`, which is all the panel needs.

## License

MIT. See `LICENSE`.
