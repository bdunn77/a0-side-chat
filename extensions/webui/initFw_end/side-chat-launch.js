import { store } from "/plugins/side_chat/webui/side-chat-store.js?v=1.2.1";

// Side Chat is opened from the sidebar quick action (and the sidebar dropdown).
// The former bottom-right floating launcher was removed because it duplicated
// that entry point. This module now only initialises the store, which attaches
// the 'side-chat-open' listener the sidebar buttons dispatch.
export default function mountSideChat() {
  store.init();
}
