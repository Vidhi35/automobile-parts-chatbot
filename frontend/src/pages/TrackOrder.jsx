import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Copy,
  MapPin,
  MessageCircle,
  Package,
  PackageSearch,
  Phone,
  Search,
  Store,
  Truck,
  User,
  XCircle,
} from "lucide-react";
import Navbar from "../components/Navbar";
import Footer from "../components/Footer";
import { ErrorBanner, Spinner, StatusBadge } from "../components/ui";
import { api, apiError } from "../lib/api";
import { formatDate, formatINR } from "../lib/format";
import { ORDER_STATUSES, STATUS_LABELS } from "../lib/constants";
import { useChat } from "../context/ChatContext";

const TIMELINE = ["new", "confirmed", "processing", "packed", "dispatched", "delivered"];

const STATUS_ICONS = {
  new: Clock,
  confirmed: CheckCircle2,
  processing: Package,
  packed: Package,
  dispatched: Truck,
  delivered: CheckCircle2,
  cancelled: XCircle,
};

function StatusTimeline({ order }) {
  if (order.status === "cancelled") {
    const cancelledAt = [...order.status_history].reverse().find((h) => h.status === "cancelled");
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4">
        <div className="flex items-center gap-2 text-sm font-bold text-rose-800">
          <XCircle size={18} /> Order cancelled
        </div>
        <p className="mt-1 text-xs text-rose-700">
          {cancelledAt?.note || "This order was cancelled. If you did not cancel it, please contact us."}
          {cancelledAt?.created_at ? ` · ${formatDate(cancelledAt.created_at)}` : ""}
        </p>
      </div>
    );
  }

  const reached = new Set(order.status_history.map((h) => h.status));
  const currentIndex = TIMELINE.indexOf(order.status);

  return (
    <ol className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {TIMELINE.map((status, index) => {
        const Icon = STATUS_ICONS[status];
        const done = reached.has(status) || index <= currentIndex;
        const current = status === order.status;
        const historyItem = order.status_history.find((h) => h.status === status);
        return (
          <li
            key={status}
            className={`relative rounded-2xl border p-3 transition ${
              current
                ? "border-amber-400 bg-amber-50 shadow-sm ring-2 ring-amber-400/30"
                : done
                ? "border-emerald-200 bg-emerald-50/60"
                : "border-slate-200 bg-white"
            }`}
          >
            <div className="flex items-center gap-2">
              <span
                className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
                  current
                    ? "bg-amber-500 text-slate-950"
                    : done
                    ? "bg-emerald-500 text-white"
                    : "bg-slate-100 text-slate-400"
                }`}
              >
                <Icon size={16} />
              </span>
              <div className="min-w-0">
                <p className={`text-sm font-bold ${done ? "text-slate-900" : "text-slate-400"}`}>
                  {STATUS_LABELS[status]}
                </p>
                <p className="truncate text-[11px] text-slate-500">
                  {historyItem ? formatDate(historyItem.created_at) : "Pending"}
                </p>
              </div>
            </div>
            {historyItem?.note && done && (
              <p className="mt-2 line-clamp-2 text-[11px] text-slate-500" title={historyItem.note}>
                {historyItem.note}
              </p>
            )}
          </li>
        );
      })}
    </ol>
  );
}

function OrderResult({ order }) {
  const [copied, setCopied] = useState(false);
  const { openWithMessage } = useChat();

  const copyNumber = async () => {
    try {
      await navigator.clipboard.writeText(order.order_number);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard not available – ignore
    }
  };

  return (
    <div className="space-y-5 animate-fade-up">
      {/* Header card */}
      <div className="card overflow-hidden">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 bg-slate-50 px-5 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Order number</p>
            <div className="mt-1 flex items-center gap-2">
              <p className="font-mono text-lg font-extrabold text-slate-900">{order.order_number}</p>
              <button
                type="button"
                onClick={copyNumber}
                title="Copy order number"
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-200 hover:text-slate-700"
              >
                <Copy size={15} />
              </button>
              {copied && <span className="text-xs font-semibold text-emerald-600">Copied!</span>}
            </div>
            <p className="mt-1 text-xs text-slate-500">Placed on {formatDate(order.created_at)}</p>
          </div>
          <div className="text-right">
            <StatusBadge status={order.status} />
            <p className="mt-2 text-xl font-extrabold text-slate-900">{formatINR(order.total_amount)}</p>
            <p className="text-xs text-slate-500">{order.items.length} item{order.items.length === 1 ? "" : "s"}</p>
          </div>
        </div>

        <div className="px-5 py-4">
          <div className="flex items-start gap-2.5 rounded-xl bg-amber-50 px-3.5 py-3 text-sm text-amber-900">
            <Truck size={17} className="mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold">{order.status_label}</p>
              <p className="mt-0.5 text-xs text-amber-800">{order.status_message}</p>
            </div>
          </div>
        </div>

        <div className="border-t border-slate-100 px-5 py-4">
          <h3 className="mb-3 text-sm font-bold text-slate-900">Order progress</h3>
          <StatusTimeline order={order} />
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.3fr_0.7fr]">
        {/* Items */}
        <div className="card overflow-hidden">
          <h3 className="border-b border-slate-100 px-5 py-3.5 text-sm font-bold text-slate-900">Items</h3>
          <ul className="divide-y divide-slate-100">
            {order.items.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-3 px-5 py-3.5">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-900">{item.product_name}</p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    <span className="font-mono">{item.part_number}</span> · {formatINR(item.unit_price)} × {item.quantity}
                  </p>
                </div>
                <p className="shrink-0 text-sm font-bold text-slate-900">{formatINR(item.line_total)}</p>
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50 px-5 py-3.5">
            <span className="text-sm font-bold text-slate-900">Total</span>
            <span className="text-lg font-extrabold text-slate-900">{formatINR(order.total_amount)}</span>
          </div>
        </div>

        {/* Customer + delivery */}
        <div className="card space-y-4 p-5">
          <div>
            <h3 className="mb-3 text-sm font-bold text-slate-900">Customer</h3>
            <ul className="space-y-2.5 text-sm text-slate-700">
              <li className="flex items-center gap-2.5">
                <User size={15} className="text-slate-400" /> {order.customer_name}
              </li>
              <li className="flex items-center gap-2.5">
                <Phone size={15} className="text-slate-400" /> {order.mobile}
              </li>
            </ul>
          </div>
          <div className="border-t border-slate-100 pt-4">
            <h3 className="mb-3 text-sm font-bold text-slate-900">
              {order.delivery_type === "pickup" ? "Pickup" : "Delivery"}
            </h3>
            {order.delivery_type === "pickup" ? (
              <p className="flex items-start gap-2.5 text-sm text-slate-700">
                <Store size={15} className="mt-0.5 shrink-0 text-slate-400" />
                Shop pickup — collect from the store once your order is ready.
              </p>
            ) : (
              <p className="flex items-start gap-2.5 text-sm text-slate-700">
                <MapPin size={15} className="mt-0.5 shrink-0 text-slate-400" />
                {order.delivery_address || "—"}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Status history */}
      <div className="card overflow-hidden">
        <h3 className="border-b border-slate-100 px-5 py-3.5 text-sm font-bold text-slate-900">Status history</h3>
        <ol className="divide-y divide-slate-100">
          {[...order.status_history].reverse().map((entry) => (
            <li key={entry.id} className="flex items-start gap-3 px-5 py-3">
              <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-amber-400" />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-slate-900">{entry.status_label || STATUS_LABELS[entry.status]}</p>
                  <p className="text-xs text-slate-500">{formatDate(entry.created_at)}</p>
                </div>
                {entry.note && <p className="mt-0.5 text-xs text-slate-600">{entry.note}</p>}
                {entry.changed_by_name && <p className="mt-0.5 text-[11px] text-slate-400">Updated by {entry.changed_by_name}</p>}
              </div>
            </li>
          ))}
        </ol>
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => openWithMessage(`Track my order ${order.order_number} mobile ${order.mobile}`)}
          className="btn btn-dark"
        >
          <MessageCircle size={16} /> Ask the chatbot about this order
        </button>
        <Link to="/" className="btn btn-outline">
          Continue shopping
        </Link>
      </div>
    </div>
  );
}

export default function TrackOrder() {
  const [searchParams] = useSearchParams();
  const [orderNumber, setOrderNumber] = useState(searchParams.get("order") || "");
  const [mobile, setMobile] = useState(searchParams.get("mobile") || "");
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [touched, setTouched] = useState(false);

  const runTrack = async (numberValue, mobileValue) => {
    setLoading(true);
    setError("");
    setOrder(null);
    try {
      const { data } = await api.post("/orders/track", {
        order_number: numberValue.trim(),
        mobile: mobileValue.trim(),
      });
      setOrder(data);
    } catch (err) {
      const status = err?.response?.status;
      if (status === 404) {
        setError(
          "The Order ID and mobile number did not match. Please check both details and try again."
        );
      } else {
        setError(apiError(err, "Could not track the order right now. Please try again."));
      }
    } finally {
      setLoading(false);
    }
  };

  // Auto-track when arriving from a shared link like /track?order=ORD-...&mobile=9876543210
  useEffect(() => {
    const qOrder = searchParams.get("order");
    const qMobile = searchParams.get("mobile");
    if (qOrder && qMobile) runTrack(qOrder, qMobile);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const submit = (event) => {
    event.preventDefault();
    setTouched(true);
    if (!orderNumber.trim() || mobile.replace(/\D/g, "").length < 10) return;
    runTrack(orderNumber, mobile);
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <Navbar />
      <main className="container-page flex-1 py-10">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-500 hover:text-slate-800">
          <ArrowLeft size={15} /> Back to home
        </Link>

        <div className="mx-auto mt-6 max-w-4xl">
          <div className="rounded-3xl bg-slate-900 p-6 text-white sm:p-8">
            <div className="flex items-start gap-4">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-amber-400 text-slate-950">
                <PackageSearch size={24} />
              </span>
              <div>
                <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Track your order</h1>
                <p className="mt-1.5 max-w-xl text-sm text-slate-300">
                  Enter your Order ID and the mobile number used when placing the order. Live status, items and
                  delivery details appear right here — no login required.
                </p>
              </div>
            </div>

            <form onSubmit={submit} className="mt-6 grid gap-3 sm:grid-cols-[1.2fr_0.9fr_auto]">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-400" htmlFor="track-order">
                  Order ID
                </label>
                <input
                  id="track-order"
                  value={orderNumber}
                  onChange={(event) => setOrderNumber(event.target.value.toUpperCase())}
                  placeholder="ORD-20261223-AB12"
                  className="input h-11 border-white/10 bg-white/10 font-mono text-white placeholder-slate-500 focus:border-amber-400"
                  autoComplete="off"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-400" htmlFor="track-mobile">
                  Mobile number
                </label>
                <input
                  id="track-mobile"
                  value={mobile}
                  onChange={(event) => setMobile(event.target.value)}
                  placeholder="9876543210"
                  inputMode="tel"
                  className="input h-11 border-white/10 bg-white/10 text-white placeholder-slate-500 focus:border-amber-400"
                  autoComplete="tel"
                />
              </div>
              <div className="flex items-end">
                <button type="submit" disabled={loading} className="btn-primary h-11 w-full px-6 sm:w-auto">
                  {loading ? (
                    <>
                      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-900/30 border-t-slate-900" />
                      Tracking…
                    </>
                  ) : (
                    <>
                      <Search size={16} /> Track Order
                    </>
                  )}
                </button>
              </div>
            </form>
            {touched && (!orderNumber.trim() || mobile.replace(/\D/g, "").length < 10) && (
              <p className="mt-2 text-xs text-amber-300">
                Both Order ID and a mobile number of at least 10 digits are required.
              </p>
            )}
          </div>

          <div className="mt-6 space-y-4">
            {error && <ErrorBanner message={error} />}
            {loading && (
              <div className="card">
                <Spinner label="Checking order status…" />
              </div>
            )}
            {!loading && order && <OrderResult order={order} />}
            {!loading && !order && !error && (
              <div className="card grid gap-4 p-6 text-sm text-slate-600 sm:grid-cols-3">
                <div className="flex items-start gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-amber-400">
                    <Package size={16} />
                  </span>
                  <p>
                    <span className="font-bold text-slate-900">Where do I find my Order ID?</span>
                    <br />
                    As soon as the order is placed, the chatbot gives you <span className="font-mono">ORD-YYYYMMDD-XXXX</span>.
                  </p>
                </div>
                <div className="flex items-start gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-amber-400">
                    <Phone size={16} />
                  </span>
                  <p>
                    <span className="font-bold text-slate-900">Which mobile number?</span>
                    <br />
                    The same number you shared when placing the order.
                  </p>
                </div>
                <div className="flex items-start gap-2.5">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-amber-400">
                    <MessageCircle size={16} />
                  </span>
                  <p>
                    <span className="font-bold text-slate-900">Track in chat too</span>
                    <br />
                    Type “Track my order” in the chat and share your Order ID + mobile number.
                  </p>
                </div>
              </div>
            )}
          </div>

          <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-bold text-slate-900">What each order status means</h2>
            <div className="mt-3 grid gap-2 text-xs text-slate-600 sm:grid-cols-2 lg:grid-cols-4">
              {ORDER_STATUSES.filter((s) => s !== "cancelled").map((status) => (
                <div key={status} className="flex items-center gap-2">
                  <StatusBadge status={status} />
                </div>
              ))}
            </div>
            <p className="mt-3 text-xs text-slate-500">
              <span className="font-semibold text-slate-700">New</span> → order received ·{" "}
              <span className="font-semibold text-slate-700">Confirmed</span> → stock reserved ·{" "}
              <span className="font-semibold text-slate-700">Processing / Packed</span> → being prepared ·{" "}
              <span className="font-semibold text-slate-700">Dispatched</span> → on the way ·{" "}
              <span className="font-semibold text-slate-700">Delivered</span> → delivered.
            </p>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
