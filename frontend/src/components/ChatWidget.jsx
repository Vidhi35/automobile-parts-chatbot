import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Bot,
  Camera,
  MessageCircle,
  Package,
  RotateCcw,
  Send,
  ShoppingCart,
  X,
} from "lucide-react";
import { useChat } from "../context/ChatContext";
import { formatINR } from "../lib/format";
import { STATUS_LABELS, STATUS_STYLES } from "../lib/constants";

function ProductMiniCard({ product, onSelect, disabled }) {
  const outOfStock = product.stock <= 0;
  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex gap-3 p-2.5">
        <img
          src={product.image_url || "/static/products/generic.svg"}
          alt={product.name}
          className="h-16 w-20 shrink-0 rounded-lg bg-slate-100 object-cover"
          loading="lazy"
          onError={(e) => {
            e.currentTarget.src = "/static/products/generic.svg";
          }}
        />
        <div className="min-w-0 flex-1">
          <p className="line-clamp-2 text-[13px] font-semibold leading-snug text-slate-900">{product.name}</p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            {product.brand ? `${product.brand} · ` : ""}
            {product.part_number}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <span className="text-sm font-bold text-slate-900">{formatINR(product.selling_price)}</span>
            <span
              className={`badge ${
                outOfStock ? "bg-rose-100 text-rose-700" : "bg-emerald-100 text-emerald-700"
              }`}
            >
              {outOfStock ? "Out of stock" : `${product.stock} in stock`}
            </span>
          </div>
        </div>
      </div>
      <div className="flex items-center justify-between gap-2 border-t border-slate-100 bg-slate-50 px-2.5 py-2">
        <p className="line-clamp-1 text-[11px] text-slate-500" title={product.compatibility_summary}>
          Fits: {product.compatibility_summary}
        </p>
        <button
          type="button"
          onClick={() => onSelect(product)}
          disabled={disabled || outOfStock}
          className="btn btn-dark btn-sm shrink-0"
        >
          <ShoppingCart className="h-3.5 w-3.5" />
          {outOfStock ? "Unavailable" : "Select"}
        </button>
      </div>
    </div>
  );
}

function OrderMiniCard({ order }) {
  if (!order) return null;
  return (
    <div className="mt-2 overflow-hidden rounded-xl border border-emerald-200 bg-emerald-50/60">
      <div className="flex items-center justify-between gap-2 border-b border-emerald-200 bg-emerald-100/70 px-3 py-2">
        <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-900">
          <Package className="h-4 w-4" />
          {order.order_number}
        </div>
        <span className={`badge ${STATUS_STYLES[order.status] || "bg-slate-100 text-slate-700"}`}>
          {STATUS_LABELS[order.status] || order.status}
        </span>
      </div>
      <div className="space-y-1 px-3 py-2 text-xs text-slate-700">
        {(order.items || []).map((item) => (
          <div key={item.id ?? item.product_id} className="flex justify-between gap-2">
            <span className="min-w-0 flex-1 truncate" title={item.product_name}>
              {item.product_name} × {item.quantity}
            </span>
            <span className="font-semibold">{formatINR(item.line_total)}</span>
          </div>
        ))}
        <div className="flex justify-between border-t border-emerald-200 pt-1.5 text-sm font-bold text-slate-900">
          <span>Total</span>
          <span>{formatINR(order.total_amount)}</span>
        </div>
        <p className="text-[11px] text-slate-500">
          {order.delivery_type === "pickup" ? "Shop Pickup" : `Delivery: ${order.delivery_address}`}
        </p>
      </div>
    </div>
  );
}

export default function ChatWidget() {
  const { open, setOpen, closeChat, messages, sending, config, ready, unread, send, sendPhoto, selectProduct, resetChat } =
    useChat();
  const [input, setInput] = useState("");
  const scrollRef = useRef(null);
  const inputRef = useRef(null);
  const photoInputRef = useRef(null);

  useEffect(() => {
    if (open && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending, open]);

  useEffect(() => {
    if (open) {
      const timer = setTimeout(() => inputRef.current?.focus(), 180);
      return () => clearTimeout(timer);
    }
  }, [open]);

  const submit = (event) => {
    event.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setInput("");
    send({ message: text });
  };

  const pickPhoto = (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || sending || !ready) return;
    const caption = input.trim();
    if (caption) setInput("");
    sendPhoto({ file, message: caption });
  };

  const lastIndex = messages.length - 1;

  return (
    <>
      {/* Floating launcher */}
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open chat assistant"
          className="fixed bottom-5 right-4 z-50 flex items-center gap-2.5 rounded-full bg-slate-900 py-3 pl-3.5 pr-4 text-sm font-semibold text-white shadow-2xl ring-4 ring-amber-400/40 transition hover:bg-slate-800 sm:right-6"
        >
          <span className="relative flex h-8 w-8 items-center justify-center rounded-full bg-amber-400 text-slate-950">
            <MessageCircle className="h-4.5 w-4.5" size={18} />
          </span>
          <span className="hidden sm:inline">Chat with us</span>
          {unread > 0 && (
            <span className="absolute -right-1 -top-1 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-rose-500 px-1 text-[11px] font-bold text-white">
              {unread}
            </span>
          )}
        </button>
      )}

      {/* Chat panel */}
      {open && (
        <section
          role="dialog"
          aria-label="AutoParts Hub chat assistant"
          className="fixed bottom-3 right-3 z-50 flex h-[min(700px,calc(100vh-1.5rem))] w-[min(430px,calc(100vw-1.5rem))] animate-chat-pop flex-col overflow-hidden rounded-2xl border border-slate-200 bg-slate-50 shadow-2xl sm:bottom-5 sm:right-5"
        >
          {/* Header */}
          <header className="flex items-center justify-between gap-2 bg-slate-900 px-4 py-3 text-white">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-amber-400 text-slate-950">
                <Bot size={20} />
                <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-slate-900 bg-emerald-400" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-bold leading-tight">{config?.business_name || "AutoParts Hub"} Assistant</p>
                <p className="truncate text-[11px] text-slate-300">
                  {sending ? "Typing…" : "Online · Live prices & stock"}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={resetChat}
                title="Start a new chat"
                aria-label="Start a new chat"
                className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
              >
                <RotateCcw size={17} />
              </button>
              <button
                type="button"
                onClick={closeChat}
                title="Close chat"
                aria-label="Close chat"
                className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
              >
                <X size={18} />
              </button>
            </div>
          </header>

          {/* Messages */}
          <div ref={scrollRef} className="thin-scroll flex-1 space-y-3 overflow-y-auto px-3 py-4">
            {!ready && messages.length === 0 && (
              <div className="space-y-2">
                <div className="h-16 w-3/4 animate-pulse rounded-2xl bg-slate-200" />
                <div className="ml-auto h-10 w-1/2 animate-pulse rounded-2xl bg-slate-200" />
                <p className="pt-2 text-center text-xs text-slate-400">Loading chat…</p>
              </div>
            )}

            {messages.map((message, index) => {
              const isBot = message.sender === "bot";
              const isLast = index === lastIndex;
              return (
                <div key={message.id} className={`flex flex-col ${isBot ? "items-start" : "items-end"}`}>
                  <div className={`flex max-w-[92%] items-end gap-2 ${isBot ? "" : "flex-row-reverse"}`}>
                    {isBot && (
                      <span className="mb-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-amber-400">
                        <Bot size={15} />
                      </span>
                    )}
                    <div
                      className={
                        isBot
                          ? `chat-bubble-bot ${message.isError ? "border-rose-200 bg-rose-50 text-rose-700" : ""}`
                          : "chat-bubble-user"
                      }
                    >
                      {message.isError && (
                        <span className="mb-1 flex items-center gap-1 text-xs font-semibold">
                          <AlertCircle size={13} /> Connection problem
                        </span>
                      )}
                      {message.image_url && (
                        <img
                          src={message.image_url}
                          alt="Uploaded spare part"
                          className="mb-1.5 max-h-56 w-full max-w-[240px] rounded-xl object-cover"
                        />
                      )}
                      {(!message.image_url || message.text !== "Photo") && <span>{message.text}</span>}

                      {isBot && message.products?.length > 0 && (
                        <div className="mt-2.5 space-y-2">
                          {message.products.map((product) => (
                            <ProductMiniCard
                              key={product.id}
                              product={product}
                              onSelect={selectProduct}
                              disabled={sending}
                            />
                          ))}
                        </div>
                      )}

                      {isBot && message.order && <OrderMiniCard order={message.order} />}
                    </div>
                  </div>

                  {/* Quick replies only under the newest bot message */}
                  {isBot && isLast && !sending && message.quick_replies?.length > 0 && (
                    <div className="ml-9 mt-2 flex flex-wrap gap-1.5">
                      {message.quick_replies.map((reply) => (
                        <button
                          key={reply}
                          type="button"
                          onClick={() => send({ message: reply })}
                          className="rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900 transition hover:bg-amber-100"
                        >
                          {reply}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}

            {sending && (
              <div className="flex items-end gap-2">
                <span className="mb-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-amber-400">
                  <Bot size={15} />
                </span>
                <div className="chat-bubble-bot flex items-center gap-1 py-3">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.3s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.15s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400" />
                </div>
              </div>
            )}
          </div>

          {/* Composer */}
          <form onSubmit={submit} className="border-t border-slate-200 bg-white p-2.5">
            <div className="flex items-center gap-2">
              <input
                ref={photoInputRef}
                type="file"
                accept="image/*"
                className="hidden"
                onChange={pickPhoto}
              />
              <button
                type="button"
                onClick={() => photoInputRef.current?.click()}
                disabled={sending || !ready}
                title="Send a photo (camera or gallery)"
                aria-label="Send a photo of the spare part"
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-slate-300 bg-white text-slate-700 transition hover:border-amber-400 hover:bg-amber-50 hover:text-amber-700 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Camera size={18} />
              </button>
              <input
                ref={inputRef}
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder="e.g. How much is a Splendor brake shoe?"
                maxLength={1000}
                disabled={sending || !ready}
                aria-label="Type your message"
                className="input flex-1 rounded-full px-4"
              />
              <button
                type="submit"
                disabled={sending || !input.trim() || !ready}
                aria-label="Send message"
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-amber-500 text-slate-950 transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Send size={17} />
              </button>
            </div>
            <p className="mt-1.5 px-2 text-center text-[10px] text-slate-400">
              Prices & stock come live from the database · Type or send a part photo in English or Hinglish
            </p>
          </form>
        </section>
      )}
    </>
  );
}
