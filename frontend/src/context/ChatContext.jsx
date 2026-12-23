import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, apiError } from "../lib/api";

const ChatContext = createContext(null);
const SID_KEY = "aph_chat_session";

function newSessionId() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") return crypto.randomUUID();
  return `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

const FALLBACK_WELCOME =
  "Hello! 👋 I'm the smart assistant for AutoParts Hub. Ask about spare-part prices, stock and vehicle compatibility, or place an order — everything comes live from the database.";

function welcomeMessage(config) {
  return {
    id: `welcome-${Date.now()}`,
    sender: "bot",
    text: config?.welcome || FALLBACK_WELCOME,
    products: [],
    order: null,
    quick_replies: config?.suggestions || [],
    image_url: "",
  };
}

export function ChatProvider({ children }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [config, setConfig] = useState(null);
  const [ready, setReady] = useState(false);
  const [sending, setSending] = useState(false);
  const [unread, setUnread] = useState(0);

  const sessionRef = useRef(localStorage.getItem(SID_KEY) || "");
  const openRef = useRef(false);
  const readyRef = useRef(false);
  const busyRef = useRef(false);
  const queueRef = useRef(null);

  useEffect(() => {
    openRef.current = open;
    if (open) setUnread(0);
  }, [open]);

  // ---- initial load: config + previous conversation (if any) ----
  useEffect(() => {
    let cancelled = false;
    (async () => {
      let cfg = null;
      try {
        cfg = (await api.get("/chat/config")).data;
      } catch {
        cfg = null;
      }
      if (cancelled) return;
      setConfig(cfg);

      let history = [];
      const sid = sessionRef.current;
      if (sid) {
        try {
          history = (await api.get(`/chat/history/${encodeURIComponent(sid)}`)).data.messages || [];
        } catch {
          history = [];
          sessionRef.current = "";
          localStorage.removeItem(SID_KEY);
        }
      }
      if (cancelled) return;

      if (history.length) {
        setMessages(
          history.map((m) => ({
            id: `h-${m.id}`,
            sender: m.sender,
            text: m.text,
            products: m.products || [],
            order: m.order || null,
            quick_replies: m.quick_replies || [],
            image_url: m.image_url || "",
          }))
        );
      } else {
        setMessages([welcomeMessage(cfg)]);
      }
      readyRef.current = true;
      setReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Run an action that was requested before the chat finished loading (e.g. "Order via chat" click)
  useEffect(() => {
    if (ready && queueRef.current) {
      const run = queueRef.current;
      queueRef.current = null;
      run();
    }
  }, [ready]);

  const send = useCallback(async ({ message = "", action = null, productId = null, label = null }) => {
    const text = (message || "").trim();
    if (!action && !text) return;
    if (busyRef.current) return;
    busyRef.current = true;
    setSending(true);

    let sid = sessionRef.current;
    if (!sid) {
      sid = newSessionId();
      sessionRef.current = sid;
      localStorage.setItem(SID_KEY, sid);
    }

    setMessages((prev) => [
      ...prev,
      {
        id: `u-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        sender: "customer",
        text: label || text,
        products: [],
        order: null,
        quick_replies: [],
        image_url: "",
      },
    ]);

    try {
      const payload = { session_id: sid, message: action === "select_product" ? "" : text };
      if (action) {
        payload.action = action;
        payload.product_id = productId;
      }
      const { data } = await api.post("/chat/message", payload);
      setMessages((prev) => [
        ...prev,
        {
          id: `b-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          sender: "bot",
          text: data.reply,
          products: data.products || [],
          order: data.order || null,
          quick_replies: data.quick_replies || [],
          image_url: "",
        },
      ]);
      if (!openRef.current) setUnread((n) => n + 1);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          sender: "bot",
          text: apiError(error, "Chat is unavailable right now. Please try again in a moment."),
          products: [],
          order: null,
          quick_replies: [],
          isError: true,
        },
      ]);
    } finally {
      busyRef.current = false;
      setSending(false);
    }
  }, []);

  const sendPhoto = useCallback(async ({ file, message = "" }) => {
    if (!file) return;
    if (busyRef.current) return;
    busyRef.current = true;
    setSending(true);

    let sid = sessionRef.current;
    if (!sid) {
      sid = newSessionId();
      sessionRef.current = sid;
      localStorage.setItem(SID_KEY, sid);
    }

    const caption = (message || "").trim();
    const previewUrl = URL.createObjectURL(file);
    setMessages((prev) => [
      ...prev,
      {
        id: `u-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        sender: "customer",
        text: caption || "Photo",
        products: [],
        order: null,
        quick_replies: [],
        image_url: previewUrl,
      },
    ]);

    try {
      const data = new FormData();
      data.append("file", file);
      data.append("session_id", sid);
      data.append("message", caption);
      const response = await api.post("/chat/photo", data, { timeout: 60000 });
      setMessages((prev) => [
        ...prev,
        {
          id: `b-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          sender: "bot",
          text: response.data.reply,
          products: response.data.products || [],
          order: response.data.order || null,
          quick_replies: response.data.quick_replies || [],
          image_url: "",
        },
      ]);
      if (!openRef.current) setUnread((n) => n + 1);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          sender: "bot",
          text: apiError(error, "Photo bhejne me problem hui. Please try again."),
          products: [],
          order: null,
          quick_replies: [],
          image_url: "",
          isError: true,
        },
      ]);
    } finally {
      busyRef.current = false;
      setSending(false);
    }
  }, []);

  const runOrQueue = useCallback((fn) => {
    if (readyRef.current) fn();
    else queueRef.current = fn;
  }, []);

  const openChat = useCallback(() => {
    setOpen(true);
  }, []);

  const closeChat = useCallback(() => setOpen(false), []);

  const selectProduct = useCallback(
    (product) => {
      if (!product) return;
      setOpen(true);
      runOrQueue(() =>
        send({
          action: "select_product",
          productId: product.id,
          label: `Select: ${product.name}`,
        })
      );
    },
    [runOrQueue, send]
  );

  const openWithProduct = useCallback(
    (product) => {
      selectProduct(product);
    },
    [selectProduct]
  );

  const openWithMessage = useCallback(
    (text) => {
      const message = (text || "").trim();
      if (!message) return;
      setOpen(true);
      runOrQueue(() => send({ message }));
    },
    [runOrQueue, send]
  );

  const resetChat = useCallback(async () => {
    if (busyRef.current) return;
    const oldSid = sessionRef.current;
    // Start a brand-new server-side conversation and best-effort reset the old one.
    sessionRef.current = "";
    localStorage.removeItem(SID_KEY);
    if (oldSid) {
      api.post("/chat/reset", { session_id: oldSid }).catch(() => {});
    }
    setMessages([welcomeMessage(config)]);
  }, [config]);

  const value = useMemo(
    () => ({
      open,
      setOpen,
      openChat,
      closeChat,
      openWithProduct,
      openWithMessage,
      selectProduct,
      messages,
      sending,
      config,
      ready,
      unread,
      send,
      sendPhoto,
      resetChat,
    }),
    [
      open, openChat, closeChat, openWithProduct, openWithMessage, selectProduct, messages, sending, config, ready,
      unread, send, sendPhoto, resetChat,
    ]
  );

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat() {
  const context = useContext(ChatContext);
  if (!context) throw new Error("useChat must be used inside <ChatProvider>");
  return context;
}
