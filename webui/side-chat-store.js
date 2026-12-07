import { createStore } from "/js/AlpineStore.js";
import { toastFrontendError } from "/components/notifications/notification-store.js";

const PANEL_STATE_KEY = "sideChat.panelState";
const runtime = { pip: null, floatWindow: null, overlay: null, watch: null, opening: false };

// The Agent Zero desktop shell is an Electron app. It may or may not expose a
// working window.open -> always-on-top interception depending on the Launcher
// build, so the shell always uses the in-app overlay instead.
function inDesktopShell() {
  const ua = navigator.userAgent || "";
  return /electron|AgentZeroLauncher|a0-launcher/i.test(ua);
}

function currentContextId() {
  try {
    return globalThis.getContext?.() || sessionStorage.getItem("lastSelectedChat") || "";
  } catch {
    return "";
  }
}

function notifyError(error, fallback) {
  console.error("Side Chat:", error);
  const detail = error?.message || String(error || fallback || "Unknown error");
  toastFrontendError(detail, "Side Chat");
}

// Side Chat is a single floating window only. This store owns nothing but the
// launcher: it remembers the preferred window size and opens/focuses the one
// floating window (Picture-in-Picture in a browser, a real always-on-top
// window inside the Agent Zero desktop shell).
const model = {
  initialized: false,
  size: { width: 440, height: 720 },
  _listenerAttached: false,

  init() {
    if (this.initialized) return;
    this.initialized = true;
    this.restoreSize();
    if (this._listenerAttached) return;
    this._listenerAttached = true;
    window.addEventListener("side-chat-open", () => this.openChat());
  },

  restoreSize() {
    try {
      const saved = JSON.parse(localStorage.getItem(PANEL_STATE_KEY) || "null");
      if (!saved || typeof saved !== "object") return;
      const width = Number(saved.width);
      const height = Number(saved.height);
      if (Number.isFinite(width)) this.size.width = Math.max(320, width);
      if (Number.isFinite(height)) this.size.height = Math.max(420, height);
    } catch {
      // Ignore malformed local UI state.
    }
  },

  saveSize() {
    try {
      localStorage.setItem(PANEL_STATE_KEY, JSON.stringify({
        width: this.size.width,
        height: this.size.height,
      }));
    } catch {
      // Local storage may be unavailable; the window still works.
    }
  },

  async openChat() {
    this.init();
    if (runtime.pip && !runtime.pip.closed) {
      try { runtime.pip.focus(); } catch { /* already focused */ }
      return;
    }
    if (runtime.floatWindow && !runtime.floatWindow.closed) {
      try { runtime.floatWindow.focus(); } catch { /* already focused */ }
      return;
    }
    if (runtime.opening) return;
    // A desktop browser can float the window with Document Picture-in-Picture.
    // The Agent Zero desktop shell has no PiP API, so ask it for a real
    // always-on-top window instead.
    const pictureInPicture = window.documentPictureInPicture;
    const embeddedShell = /electron/i.test(navigator.userAgent || "");
    if (!embeddedShell && window.top === window && pictureInPicture?.requestWindow) {
      runtime.opening = true;
      let pip;
      try {
        // Call on the original launcher click, before any asynchronous work.
        pip = await pictureInPicture.requestWindow({
          width: Math.round(this.size.width),
          height: Math.round(this.size.height),
        });
        this.mountPictureInPicture(pip);
      } catch (error) {
        if (pip && !pip.closed) pip.close();
        console.warn("Side Chat Picture-in-Picture unavailable:", error);
        await this.openFloat();
      } finally {
        runtime.opening = false;
      }
      return;
    }
    await this.openFloat();
  },

  async openFloat() {
    if (runtime.opening) return;
    runtime.opening = true;
    let win = null;
    try {
      const url = new URL("/plugins/side_chat/webui/popout.html?v=1.2.1", window.location.origin);
      // The desktop shell turns a0_float=1 into a separate always-on-top window.
      url.searchParams.set("a0_float", "1");
      const source = currentContextId();
      if (source) url.searchParams.set("source_context", source);
      const width = Math.max(320, Math.min(Math.round(this.size.width) || 440, 1600));
      const height = Math.max(420, Math.min(Math.round(this.size.height) || 720, 1400));
      win = window.open(
        url.href,
        "a0-side-chat",
        `popup=yes,a0float=1,width=${width},height=${height}`,
      );
    } catch (error) {
      console.warn("Side Chat floating window failed:", error);
    } finally {
      runtime.opening = false;
    }
    if (!win) {
      toastFrontendError(
        "Side Chat opens as a floating window, but the browser blocked it. Allow pop-ups for this site, then click Side Chat again.",
        "Side Chat",
      );
      return;
    }
    runtime.floatWindow = win;
    try { win.focus(); } catch { /* focus is best effort */ }
    if (runtime.watch) clearInterval(runtime.watch);
    runtime.watch = setInterval(() => {
      if (!win.closed) return;
      clearInterval(runtime.watch);
      runtime.watch = null;
      if (runtime.floatWindow === win) runtime.floatWindow = null;
    }, 1000);
    this.saveSize();
  },

  mountPictureInPicture(pip) {
    const doc = pip.document;
    doc.title = "Side Chat";
    doc.body.style.cssText = "margin:0;background:#131313";
    // Use a fresh document to keep Alpine bindings alive. No live DOM moves,
    // no navigation of the main window, and no ordinary browser pop-up.
    pip.sideChatHost = {
      sourceContextId: currentContextId,
      close: () => {
        try { pip.close(); } catch { /* already closed */ }
      },
    };
    const frame = doc.createElement("iframe");
    frame.title = "Side Chat";
    frame.style.cssText = "display:block;border:0;width:100vw;height:100vh";
    frame.src = new URL("/plugins/side_chat/webui/picture-in-picture.html?v=1.2.1", window.location.origin).href;
    doc.body.append(frame);
    pip.addEventListener("pagehide", () => {
      if (runtime.pip !== pip) return;
      runtime.pip = null;
    }, { once: true });
    runtime.pip = pip;
    this.saveSize();
  },
};

export const store = createStore("sideChat", model);
