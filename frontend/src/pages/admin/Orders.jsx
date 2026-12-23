import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock,
  Copy,
  ExternalLink,
  History,
  MapPin,
  Package,
  Phone,
  RefreshCw,
  Search,
  Store,
  Truck,
  User,
  X,
} from "lucide-react";
import { EmptyState, ErrorBanner, Modal, Pagination, Spinner, StatusBadge } from "../../components/ui";
import { api, apiError } from "../../lib/api";
import { formatDate, formatINR } from "../../lib/format";
import { ORDER_STATUSES, STATUS_LABELS } from "../../lib/constants";

const PAGE_SIZE = 10;

const STATUS_TABS = [{ value: "", label: "All" }, ...ORDER_STATUSES.map((s) => ({ value: s, label: STATUS_LABELS[s] }))];

const NEXT_HINTS = {
  confirmed: "Confirming reserves/deducts stock immediately (transactional).",
  processing: "The order will be marked as being prepared/packed.",
  packed: "The order is packed — ready for dispatch.",
  dispatched: "The order has been sent to the customer.",
  delivered: "The order has reached the customer. This is the final status.",
  cancelled: "Cancelling restores stock (if the order was confirmed). This is the final status.",
};

function OrderDetailModal({ orderId, onClose, onChanged }) {
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [nextStatus, setNextStatus] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState("");
  const [copied, setCopied] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get(`/admin/orders/${orderId}`);
      setOrder(data);
      setNextStatus("");
      setNote("");
      setActionError("");
    } catch (err) {
      setError(apiError(err, "Could not load the order."));
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    if (orderId) load();
  }, [orderId, load]);

  const applyStatus = async () => {
    if (!nextStatus || !order) return;
    setSaving(true);
    setActionError("");
    try {
      const { data } = await api.patch(`/admin/orders/${order.id}/status`, { status: nextStatus, note: note.trim() });
      setOrder(data);
      setNextStatus("");
      setNote("");
      onChanged?.();
    } catch (err) {
      setActionError(apiError(err, "Could not update the order status."));
    } finally {
      setSaving(false);
    }
  };

  const copyTrackingLink = async () => {
    if (!order) return;
    const url = `${window.location.origin}/track?order=${encodeURIComponent(order.order_number)}&mobile=${encodeURIComponent(order.mobile)}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      window.prompt("Copy tracking link:", url);
    }
  };

  return (
    <Modal
      open={Boolean(orderId)}
      onClose={saving ? undefined : onClose}
      title={order ? `Order ${order.order_number}` : "Order details"}
      subtitle={order ? `Placed ${formatDate(order.created_at)} · ${order.items.length} item(s) · ${formatINR(order.total_amount)}` : undefined}
      maxWidth="max-w-3xl"
    >
      {loading && !order ? (
        <Spinner label="Loading order…" />
      ) : error && !order ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : order ? (
        <div className="space-y-5">
          {/* Status header */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3">
            <div className="flex items-center gap-3">
              <StatusBadge status={order.status} />
              <div className="text-xs text-slate-500">
                <p className="font-semibold text-slate-700">{order.status_label}</p>
                <p>{order.status_message}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={copyTrackingLink} className="btn btn-outline btn-sm">
                <Copy size={13} /> {copied ? "Link copied!" : "Copy tracking link"}
              </button>
              <button type="button" onClick={load} disabled={loading} className="btn btn-ghost btn-sm" title="Refresh order">
                <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
              </button>
            </div>
          </div>

          {/* Update status */}
          <section className="rounded-2xl border border-amber-200 bg-amber-50/60 p-4">
            <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Truck size={16} className="text-amber-600" /> Update order status
            </h3>
            {order.allowed_next_statuses.length === 0 ? (
              <p className="mt-2 text-sm text-slate-600">
                This order has no next step — the status <span className="font-semibold">{STATUS_LABELS[order.status]}</span>{" "}
                is final.
              </p>
            ) : (
              <>
                <div className="mt-3 flex flex-wrap gap-2">
                  {order.allowed_next_statuses.map((status) => (
                    <button
                      key={status}
                      type="button"
                      onClick={() => {
                        setNextStatus(status);
                        setActionError("");
                      }}
                      className={`rounded-xl border px-3 py-2 text-xs font-bold transition ${
                        nextStatus === status
                          ? status === "cancelled"
                            ? "border-rose-500 bg-rose-600 text-white"
                            : "border-slate-900 bg-slate-900 text-white"
                          : status === "cancelled"
                          ? "border-rose-200 bg-white text-rose-700 hover:bg-rose-50"
                          : "border-slate-300 bg-white text-slate-700 hover:border-slate-900 hover:bg-white"
                      }`}
                    >
                      {status === "cancelled" ? "Cancel order" : `Mark ${STATUS_LABELS[status]}`}
                    </button>
                  ))}
                </div>

                {nextStatus && (
                  <div className="mt-3 space-y-3 rounded-xl border border-amber-200 bg-white p-3.5">
                    <p className="flex items-start gap-2 text-xs text-slate-600">
                      {nextStatus === "cancelled" ? (
                        <AlertTriangle size={15} className="mt-0.5 shrink-0 text-rose-500" />
                      ) : (
                        <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-emerald-600" />
                      )}
                      <span>
                        <span className="font-semibold text-slate-800">
                          {STATUS_LABELS[order.status]} → {STATUS_LABELS[nextStatus]}:
                        </span>{" "}
                        {NEXT_HINTS[nextStatus]}
                      </span>
                    </p>
                    <div>
                      <label className="label" htmlFor="order-note">Note for the customer (optional)</label>
                      <input
                        id="order-note"
                        value={note}
                        onChange={(event) => setNote(event.target.value)}
                        placeholder={
                          nextStatus === "dispatched"
                            ? "e.g. Courier: Delhivery · AWB 123456789"
                            : nextStatus === "confirmed"
                            ? "e.g. Stock reserved, packing soon"
                            : "Optional note shown in tracking"
                        }
                        maxLength={255}
                        className="input"
                      />
                    </div>
                    {actionError && (
                      <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
                        {actionError}
                      </div>
                    )}
                    <div className="flex justify-end gap-2">
                      <button type="button" onClick={() => setNextStatus("")} disabled={saving} className="btn btn-outline btn-sm">
                        Cancel selection
                      </button>
                      <button
                        type="button"
                        onClick={applyStatus}
                        disabled={saving}
                        className={`btn btn-sm ${nextStatus === "cancelled" ? "btn-danger" : "btn-dark"}`}
                      >
                        {saving ? "Updating…" : `Confirm: ${STATUS_LABELS[nextStatus]}`}
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </section>

          {/* Items */}
          <section className="overflow-hidden rounded-2xl border border-slate-200">
            <h3 className="flex items-center gap-2 border-b border-slate-100 bg-slate-50 px-4 py-2.5 text-sm font-bold text-slate-900">
              <Package size={15} className="text-slate-400" /> Items
            </h3>
            <ul className="divide-y divide-slate-100">
              {order.items.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">{item.product_name}</p>
                    <p className="text-xs text-slate-500">
                      <span className="font-mono">{item.part_number}</span> · {formatINR(item.unit_price)} × {item.quantity}
                    </p>
                  </div>
                  <span className="shrink-0 text-sm font-bold text-slate-900">{formatINR(item.line_total)}</span>
                </li>
              ))}
            </ul>
            <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50 px-4 py-2.5 text-sm">
              <span className="font-bold text-slate-900">Total</span>
              <span className="text-base font-extrabold text-slate-900">{formatINR(order.total_amount)}</span>
            </div>
          </section>

          {/* Customer + delivery */}
          <section className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 p-4">
              <h3 className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                <User size={14} /> Customer
              </h3>
              <p className="text-sm font-semibold text-slate-900">{order.customer_name}</p>
              <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
                <Phone size={13} className="text-slate-400" /> {order.mobile}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 p-4">
              <h3 className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                {order.delivery_type === "pickup" ? <Store size={14} /> : <MapPin size={14} />}
                {order.delivery_type === "pickup" ? "Shop pickup" : "Home delivery"}
              </h3>
              <p className="text-sm text-slate-700">
                {order.delivery_type === "pickup" ? "Customer will collect from the store." : order.delivery_address || "—"}
              </p>
            </div>
          </section>

          {/* History */}
          <section>
            <h3 className="mb-2 flex items-center gap-2 text-sm font-bold text-slate-900">
              <History size={15} className="text-slate-400" /> Status history
            </h3>
            <ol className="space-y-2.5 border-l-2 border-slate-200 pl-4">
              {order.status_history.map((entry) => (
                <li key={entry.id} className="relative">
                  <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-amber-400" />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-900">{entry.status_label || STATUS_LABELS[entry.status]}</p>
                    <p className="text-xs text-slate-500">{formatDate(entry.created_at)}</p>
                  </div>
                  {entry.note && <p className="text-xs text-slate-600">{entry.note}</p>}
                  <p className="text-[11px] text-slate-400">{entry.changed_by_name ? `By ${entry.changed_by_name}` : "System"}</p>
                </li>
              ))}
            </ol>
          </section>

          <div className="flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-4">
            <a
              href={`/track?order=${encodeURIComponent(order.order_number)}&mobile=${encodeURIComponent(order.mobile)}`}
              target="_blank"
              rel="noreferrer"
              className="btn btn-outline btn-sm"
            >
              <ExternalLink size={14} /> Open customer tracking page
            </a>
            <button type="button" onClick={onClose} disabled={saving} className="btn-dark btn-sm">
              Close
            </button>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}

export default function Orders() {
  const [status, setStatus] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [activeOrderId, setActiveOrderId] = useState(null);

  const refresh = useCallback(() => setReloadKey((k) => k + 1), []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(searchInput.trim());
      setPage(1);
    }, 350);
    return () => clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    const params = { page, page_size: PAGE_SIZE };
    if (status) params.status = status;
    if (q) params.q = q;
    api
      .get("/admin/orders", { params })
      .then((response) => {
        if (!cancelled) setData(response.data);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load orders."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, status, q, reloadKey]);

  return (
    <div className="space-y-5">
      <div className="card p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-1.5">
            {STATUS_TABS.map((tab) => (
              <button
                key={tab.value || "all"}
                type="button"
                onClick={() => {
                  setStatus(tab.value);
                  setPage(1);
                }}
                className={`rounded-full px-3 py-1.5 text-xs font-bold transition ${
                  status === tab.value
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <div className="relative w-full lg:w-72">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Order ID, customer name or mobile…"
              aria-label="Search orders"
              className="input pl-9"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => setSearchInput("")}
                aria-label="Clear search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X size={14} />
              </button>
            )}
          </div>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={refresh} />}

      <div className="card overflow-hidden">
        {loading && data.items.length === 0 ? (
          <Spinner label="Loading orders…" className="py-20" />
        ) : data.items.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title={status || q ? "No orders match these filters" : "No orders yet"}
            hint={
              status || q
                ? "Try a different status or search term."
                : "When a customer orders through the chatbot, it appears here instantly. You can confirm the status to reserve stock."
            }
            action={
              status || q ? (
                <button
                  type="button"
                  onClick={() => {
                    setStatus("");
                    setSearchInput("");
                  }}
                  className="btn btn-outline btn-sm"
                >
                  Clear filters
                </button>
              ) : null
            }
          />
        ) : (
          <>
            <div className={`overflow-x-auto transition-opacity ${loading ? "opacity-60" : ""}`}>
              <table className="w-full min-w-[900px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Order</th>
                    <th className="th">Customer</th>
                    <th className="th">Items</th>
                    <th className="th">Delivery</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Total</th>
                    <th className="th text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((order) => (
                    <tr key={order.id} className="hover:bg-slate-50/70">
                      <td className="td">
                        <p className="font-mono text-xs font-bold text-slate-900">{order.order_number}</p>
                        <p className="mt-0.5 flex items-center gap-1 text-[11px] text-slate-500">
                          <Clock size={11} /> {formatDate(order.created_at)}
                        </p>
                      </td>
                      <td className="td">
                        <p className="font-semibold text-slate-900">{order.customer_name}</p>
                        <p className="text-xs text-slate-500">{order.mobile}</p>
                      </td>
                      <td className="td">
                        <p className="max-w-[200px] truncate text-xs text-slate-700" title={order.items.map((i) => `${i.product_name} × ${i.quantity}`).join(", ")}>
                          {order.items[0]?.product_name || "—"}
                          {order.items.length > 1 ? ` +${order.items.length - 1} more` : ""}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {order.items.reduce((sum, item) => sum + item.quantity, 0)} unit(s)
                        </p>
                      </td>
                      <td className="td">
                        <span className={`badge ${order.delivery_type === "pickup" ? "bg-slate-100 text-slate-700" : "bg-sky-100 text-sky-800"}`}>
                          {order.delivery_type === "pickup" ? "Pickup" : "Delivery"}
                        </span>
                      </td>
                      <td className="td">
                        <StatusBadge status={order.status} />
                        {order.allowed_next_statuses.length > 0 && (
                          <p className="mt-1 text-[11px] text-slate-500">
                            Next: {order.allowed_next_statuses.map((s) => STATUS_LABELS[s]).join(" / ")}
                          </p>
                        )}
                      </td>
                      <td className="td text-right font-bold text-slate-900">{formatINR(order.total_amount)}</td>
                      <td className="td text-right">
                        <button type="button" onClick={() => setActiveOrderId(order.id)} className="btn btn-dark btn-sm">
                          View / Update
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
          </>
        )}
      </div>

      <p className="text-xs text-slate-500">
        Stock is deducted only when an order is marked <span className="font-semibold text-slate-700">Confirmed</span> (and
        restored on cancellation). Every status change is shown to the customer instantly on the tracking page and in the chatbot.
      </p>

      {activeOrderId && (
        <OrderDetailModal
          orderId={activeOrderId}
          onClose={() => setActiveOrderId(null)}
          onChanged={refresh}
        />
      )}
    </div>
  );
}
