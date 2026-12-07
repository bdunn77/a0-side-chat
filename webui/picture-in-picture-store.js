import { createStore } from "/js/AlpineStore.js";
import { callJsonApi } from "/js/api.js";
import { renderSafeMarkdown } from "/js/safe-markdown.js";

const POLL_ACTIVE_MS = 350;
const POLL_IDLE_MS = 1000;

function sourceContextId() {
  return window.parent.sideChatHost?.sourceContextId() || "";
}

function cleanText(value) {
  return String(value ?? "");
}

function visibleLog(item) {
  const type = item?.type;
  return type === "user" || type === "response" || type === "error";
}

function toMessage(item) {
  const type = item?.type;
  const role = type === "user" ? "user" : type === "error" ? "error" : "assistant";
  const content = cleanText(item?.content);
  return {
    no: Number(item?.no ?? -1),
    role,
    content,
    html: role === "assistant" ? renderSafeMarkdown(content) : "",
    finished: Boolean(item?.kvps?.finished),
    timestamp: Number(item?.timestamp || 0),
  };
}

const model = {
  initialized: false,
  loading: false,
  sending: false,
  context: "",
  sourceContext: "",
  logGuid: "",
  logVersion: 0,
  logs: [],
  message: "",
  presets: { agent_profile: "", project_name: "", model_preset: "" },
  presetChoices: [], selectedPreset: "", presetBusy: false,
  status: "",
  error: "",
  stickToBottom: true,
  pollTimer: null,
  pollPromise: null,

  init() {
    if (this.initialized) return;
    this.initialized = true;
    void this.refreshSession()
      .then(() => this.startPolling())
      .catch((error) => this.fail(error, "Could not open Side Chat."));
  },

  fail(error, fallback) {
    console.error("Side Chat Picture-in-Picture:", error);
    this.error = error?.message || String(error || fallback || "Unknown error");
    this.status = "";
    this.loading = false;
    this.sending = false;
  },

  get presetLabel() {
    const parts = [];
    if (this.presets.agent_profile) parts.push(this.presets.agent_profile);
    const modelPreset = this.selectedPreset || this.presets.model_preset;
    if (modelPreset) parts.push(modelPreset);
    if (this.presets.project_name) parts.push(`project: ${this.presets.project_name}`);
    return parts.join(" · ") || "Current chat preset";
  },

  get visibleMessages() {
    return this.logs
      .filter(visibleLog)
      .map(toMessage)
      .filter((message) => message.content.trim() || message.role === "assistant");
  },

  async refreshSession() {
    this.sourceContext = sourceContextId();
    const result = await callJsonApi("/plugins/side_chat/session", {
      source_context: this.sourceContext,
    });
    this.applySession(result);
    return result;
  },

  applySession(result) {
    if (!result?.ok || !result?.context) {
      throw new Error("Side Chat could not start.");
    }
    const changed = this.context !== result.context;
    this.context = result.context;
    this.presets = result.presets || this.presets;
    if (!this.presetChoices.length) void this.loadPresets();
    if (changed || !this.logGuid || this.logGuid !== result.log_guid) {
      this.logs = [];
      this.logVersion = 0;
    }
    this.logGuid = result.log_guid || this.logGuid;
    this.status = result.running ? "Working…" : "";
    this.error = "";
    this.loading = false;
    document.title = `Side Chat — ${this.presetLabel}`;
    if (changed) this.stickToBottom = true;
    this.scrollToBottomSoon(changed);
  },

  async loadPresets() {
    try {
      const result = await callJsonApi("/plugins/side_chat/presets", { action: "list" });
      if (result?.ok) {
        this.presetChoices = result.presets || [];
        this.selectedPreset = result.selected || "";
      }
    } catch (error) {
      console.warn("Side Chat preset list failed:", error);
    }
  },

  async selectPreset(name) {
    const chosen = String(name || "").trim();
    if (!chosen || this.presetBusy) return;
    this.presetBusy = true;
    try {
      const result = await callJsonApi("/plugins/side_chat/presets", { action: "select", name: chosen });
      if (result?.ok) {
        this.selectedPreset = result.selected || chosen;
        this.presets = { ...this.presets, model_preset: this.selectedPreset };
        document.title = `Side Chat — ${this.presetLabel}`;
      }
    } catch (error) {
      this.fail(error, "Could not switch the Side Chat model preset.");
    } finally {
      this.presetBusy = false;
    }
  },

  async newChat() {
    this.loading = true;
    this.status = "";
    this.error = "";
    try {
      const result = await callJsonApi("/plugins/side_chat/new_chat", {
        source_context: sourceContextId(),
      });
      this.logs = [];
      this.logVersion = 0;
      this.logGuid = "";
      this.stickToBottom = true;
      this.applySession(result);
      this.message = "";
      this.focusComposer();
      this.scrollToBottomSoon(true);
    } catch (error) {
      this.fail(error, "Could not start a new Side Chat.");
    } finally {
      this.loading = false;
    }
  },

  async sendMessage() {
    const text = this.message.trim();
    if (!text || this.sending) return;
    this.sending = true;
    this.stickToBottom = true;
    this.status = "Working…";
    this.error = "";
    try {
      // Do not block the send on an extra session round-trip; refresh only
      // when this window has no context yet.
      if (!this.context) await this.refreshSession();
      await callJsonApi("/message_async", {
        context: this.context,
        text,
        message_id: `side-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`,
      });
      this.message = "";
      this.scrollToBottomSoon(true);
      this.startPolling();
    } catch (error) {
      this.fail(error, "Could not send the Side Chat message.");
    } finally {
      this.sending = false;
    }
  },

  startPolling() {
    if (this.pollTimer) return;
    this.schedulePoll(0);
  },

  schedulePoll(delay) {
    if (this.pollTimer) clearTimeout(this.pollTimer);
    this.pollTimer = setTimeout(() => {
      this.pollTimer = null;
      void this.poll().finally(() => {
        this.schedulePoll(this.status ? POLL_ACTIVE_MS : POLL_IDLE_MS);
      });
    }, delay);
  },

  stopPolling() {
    if (this.pollTimer) clearTimeout(this.pollTimer);
    this.pollTimer = null;
  },

  async poll() {
    if (!this.context || this.pollPromise) return;
    this.pollPromise = (async () => {
      const result = await callJsonApi("/plugins/side_chat/state", {
        context: this.context,
        log_from: this.logVersion,
      });
      if (!result?.ok) return;
      if (result.stale) {
        this.context = "";
        this.logGuid = "";
        this.logVersion = 0;
        this.logs = [];
        await this.refreshSession();
        return;
      }
      if (result.context !== this.context) return;
      if (result.log_guid && this.logGuid && result.log_guid !== this.logGuid) {
        this.logs = [];
        this.logVersion = 0;
        this.logGuid = result.log_guid;
        return;
      }
      this.logGuid = result.log_guid || this.logGuid;
      const transcriptChanged = result.logs?.some(visibleLog);
      const previousStatus = this.status;
      if (Array.isArray(result.logs) && result.logs.length) {
        this.mergeLogs(result.logs);
      }
      this.logVersion = Number(result.log_version ?? this.logVersion);
      if (result.presets) this.presets = result.presets;
      this.status = result.running ? (result.progress || "Working…") : "";
      if (!result.running) this.error = "";
      if (transcriptChanged || previousStatus !== this.status) this.scrollToBottomSoon();
    })().catch((error) => {
      console.error("Side Chat Picture-in-Picture poll failed:", error);
      this.status = "Connection issue — retrying";
    }).finally(() => {
      this.pollPromise = null;
    });
    return this.pollPromise;
  },

  mergeLogs(items) {
    const byNo = new Map(this.logs.map((item) => [Number(item.no), item]));
    for (const item of items) {
      if (item && Number.isFinite(Number(item.no))) {
        byNo.set(Number(item.no), item);
      }
    }
    this.logs = Array.from(byNo.values()).sort(
      (a, b) => Number(a.no) - Number(b.no),
    );
  },

  async stop() {
    if (!this.context) return;
    try {
      await callJsonApi("/stop", { context: this.context });
      this.status = "";
    } catch (error) {
      this.fail(error, "Could not stop Side Chat.");
    }
  },

  onMessagesScroll(event) {
    const el = event?.currentTarget || event?.target;
    if (!el) return;
    this.stickToBottom =
      el.scrollHeight - el.scrollTop - el.clientHeight <= 4;
  },

  jumpToLatest() {
    this.stickToBottom = true;
    this.scrollToBottomSoon(true);
  },

  scrollToBottomSoon(force = false) {
    if (!force && !this.stickToBottom) return;
    requestAnimationFrame(() => {
      // The user may have scrolled up since the frame was scheduled.
      if (!this.stickToBottom) return;
      const el = document.getElementById("side-chat-messages");
      el?.scrollTo({ top: el.scrollHeight, behavior: "instant" });
    });
  },

  focusComposer() {
    requestAnimationFrame(() => {
      document.getElementById("side-chat-input")?.focus();
    });
  },

  onComposerKeydown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void this.sendMessage();
    }
  },

  closeWindow() {
    const host = window.parent.sideChatHost;
    if (host?.close) host.close();
    else window.close();
  },
};

export const store = createStore("sideChatPip", model);
