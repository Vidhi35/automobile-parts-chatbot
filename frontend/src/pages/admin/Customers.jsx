import { useCallback, useEffect, useState } from "react";
import { CalendarClock, IndianRupee, MapPin, Phone, Search, ShoppingBag, User, Users, X } from "lucide-react";
import { EmptyState, ErrorBanner, Modal, Pagination, Spinner, StatusBadge } from "../../components/ui";
import { api, apiError } from "../../lib/api";
import { formatDate, formatINR, initials } from "../../lib/format";

const PAGE_SIZE = 10;

function CustomerDetailModal({ customerId, onClose }) {
  const [customer, setCustomer] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get(`/admin/customers/${customerId}`);
      setCustomer(data);
    } catch (err) {
      setError(apiError(err, "Could not load customer details."));
    } finally {
      setLoading(false);
    }
  }, [customerId]);

  useEffect(() => {
    if (customerId) load();
  }, [customerId, load]);

  return (
    <Modal
      open={Boolean(customerId)}
      onClose={onClose}
      title={customer ? customer.name : "Customer details"}
      subtitle={customer ? `${customer.mobile} · joined ${formatDate(customer.created_at, false)}` : undefined}
      maxWidth="max-w-2xl"
    >
      {loading && !customer ? (
        <Spinner label="Loading customer…" />
      ) : error && !customer ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : customer ? (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Total orders</p>
              <p className="mt-1 text-2xl font-extrabold text-slate-900">{customer.total_orders}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Total spent</p>
              <p className="mt-1 text-2xl font-extrabold text-slate-900">{formatINR(customer.total_spent)}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Last order</p>
              <p className="mt-2 text-sm font-bold text-slate-900">{formatDate(customer.last_order_at, false)}</p>
            </div>
          </div>

          <div className="space-y-2 rounded-2xl border border-slate-200 p-4 text-sm text-slate-700">
            <p className="flex items-center gap-2">
              <Phone size={15} className="text-slate-400" /> {customer.mobile}
            </p>
            <p className="flex items-start gap-2">
              <MapPin size={15} className="mt-0.5 shrink-0 text-slate-400" />
              {customer.address || "No delivery address saved (pickup orders only, or not provided)."}
            </p>
          </div>

          <div>
            <h3 className="mb-2 flex items-center gap-2 text-sm font-bold text-slate-900">
              <ShoppingBag size={15} className="text-slate-400" /> Order history
            </h3>
            {customer.orders.length === 0 ? (
              <p className="rounded-xl bg-slate-50 px-4 py-4 text-sm text-slate-500">No orders yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 overflow-hidden rounded-2xl border border-slate-200">
                {customer.orders.map((order) => (
                  <li key={order.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                    <div className="min-w-0">
                      <p className="font-mono text-xs font-bold text-slate-900">{order.order_number}</p>
                      <p className="mt-0.5 max-w-[300px] truncate text-xs text-slate-500">
                        {order.items.map((item) => `${item.product_name} × ${item.quantity}`).join(", ")}
                      </p>
                      <p className="text-[11px] text-slate-400">{formatDate(order.created_at)}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge status={order.status} />
                      <span className="text-sm font-bold text-slate-900">{formatINR(order.total_amount)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex justify-end border-t border-slate-100 pt-4">
            <button type="button" onClick={onClose} className="btn-dark btn-sm">
              Close
            </button>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}

export default function Customers() {
  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [activeId, setActiveId] = useState(null);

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
    api
      .get("/admin/customers", { params: { page, page_size: PAGE_SIZE, q: q || undefined } })
      .then((response) => {
        if (!cancelled) setData(response.data);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load customers."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, q, reloadKey]);

  return (
    <div className="space-y-5">
      <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-slate-600">
          <span className="font-bold text-slate-900">{data.total}</span> customer{data.total === 1 ? " has" : "s have"}
          ordered through the chatbot. Ordering again with the same mobile number keeps a single customer record.
        </p>
        <div className="relative w-full sm:w-72">
          <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search name or mobile…"
            aria-label="Search customers"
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

      {error && <ErrorBanner message={error} onRetry={refresh} />}

      <div className="card overflow-hidden">
        {loading && data.items.length === 0 ? (
          <Spinner label="Loading customers…" className="py-20" />
        ) : data.items.length === 0 ? (
          <EmptyState
            icon={Users}
            title={q ? "No customers match your search" : "No customers yet"}
            hint={q ? "Try a different name or mobile number." : "Customer records are created automatically when someone places an order via the chatbot."}
          />
        ) : (
          <>
            <div className={`overflow-x-auto transition-opacity ${loading ? "opacity-60" : ""}`}>
              <table className="w-full min-w-[860px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Customer</th>
                    <th className="th">Address</th>
                    <th className="th text-right">Orders</th>
                    <th className="th text-right">Total spent</th>
                    <th className="th">Last order</th>
                    <th className="th text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((customer) => (
                    <tr key={customer.id} className="hover:bg-slate-50/70">
                      <td className="td">
                        <div className="flex items-center gap-3">
                          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-extrabold text-amber-400">
                            {initials(customer.name)}
                          </span>
                          <div className="min-w-0">
                            <p className="truncate font-semibold text-slate-900">{customer.name}</p>
                            <p className="text-xs text-slate-500">{customer.mobile}</p>
                          </div>
                        </div>
                      </td>
                      <td className="td">
                        <p className="max-w-[240px] truncate text-xs text-slate-600" title={customer.address}>
                          {customer.address || "—"}
                        </p>
                      </td>
                      <td className="td text-right">
                        <span className="inline-flex items-center gap-1 font-bold text-slate-900">
                          <ShoppingBag size={13} className="text-slate-400" /> {customer.total_orders}
                        </span>
                      </td>
                      <td className="td text-right font-bold text-slate-900">
                        <span className="inline-flex items-center gap-0.5">
                          <IndianRupee size={13} className="text-slate-400" />
                          {Number(customer.total_spent).toLocaleString("en-IN")}
                        </span>
                      </td>
                      <td className="td whitespace-nowrap text-xs text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <CalendarClock size={13} /> {formatDate(customer.last_order_at, false)}
                        </span>
                      </td>
                      <td className="td text-right">
                        <button type="button" onClick={() => setActiveId(customer.id)} className="btn btn-outline btn-sm">
                          <User size={13} /> View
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

      {activeId && <CustomerDetailModal customerId={activeId} onClose={() => setActiveId(null)} />}
    </div>
  );
}
