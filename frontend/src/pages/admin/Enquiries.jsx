import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  MessageSquareWarning,
  RotateCcw,
  Search,
  UserRound,
  X,
} from "lucide-react";
import { EmptyState, ErrorBanner, Pagination, Spinner } from "../../components/ui";
import { api, apiError } from "../../lib/api";
import { formatDate } from "../../lib/format";

const PAGE_SIZE = 12;
const TABS = [
  { value: "all", label: "All" },
  { value: "open", label: "Open" },
  { value: "resolved", label: "Resolved" },
];

export default function Enquiries() {
  const [status, setStatus] = useState("all");
  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [busyId, setBusyId] = useState(null);
  const [toast, setToast] = useState("");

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
    const params = { page, page_size: PAGE_SIZE, status };
    if (q) params.q = q;
    api
      .get("/admin/enquiries", { params })
      .then((response) => {
        if (!cancelled) setData(response.data);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load enquiries."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, status, q, reloadKey]);

  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  const updateStatus = async (enquiry, nextStatus) => {
    setBusyId(enquiry.id);
    setError("");
    try {
      await api.patch(`/admin/enquiries/${enquiry.id}`, { status: nextStatus });
      setToast(nextStatus === "resolved" ? "Enquiry resolved." : "Enquiry re-opened.");
      refresh();
    } catch (err) {
      setError(apiError(err, "Could not update the enquiry."));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5">
      {toast && (
        <div role="status" className="fixed bottom-5 left-1/2 z-[70] -translate-x-1/2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-2xl">
          {toast}
        </div>
      )}

      <div className="card p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-1.5">
            {TABS.map((tab) => (
              <button
                key={tab.value}
                type="button"
                onClick={() => {
                  setStatus(tab.value);
                  setPage(1);
                }}
                className={`rounded-full px-3.5 py-1.5 text-xs font-bold transition ${
                  status === tab.value
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          <div className="relative w-full lg:w-80">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search customer query…"
              aria-label="Search enquiries"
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
        <p className="mt-3 text-xs text-slate-500">
          Every product search in the chatbot is logged. A query that found no matching product (or asked for an
          out-of-stock part) becomes an <span className="font-semibold text-slate-700">Open</span> enquiry — you can
          resolve it by adding a new product or calling the customer.
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={refresh} />}

      <div className="card overflow-hidden">
        {loading && data.items.length === 0 ? (
          <Spinner label="Loading enquiries…" className="py-20" />
        ) : data.items.length === 0 ? (
          <EmptyState
            icon={MessageSquareWarning}
            title={status !== "all" || q ? "No enquiries match these filters" : "No enquiries yet"}
            hint={
              status !== "all" || q
                ? "Try a different tab or search term."
                : "When a customer asks for a part that isn't in the catalogue, it will show up here."
            }
            action={
              status !== "all" || q ? (
                <button
                  type="button"
                  onClick={() => {
                    setStatus("all");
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
              <table className="w-full min-w-[880px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Customer query</th>
                    <th className="th">Status</th>
                    <th className="th">Matched product</th>
                    <th className="th">Session</th>
                    <th className="th">Received</th>
                    <th className="th text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((enquiry) => (
                    <tr key={enquiry.id} className="align-top hover:bg-slate-50/70">
                      <td className="td">
                        <p className="max-w-[340px] whitespace-pre-line break-words font-medium text-slate-900">
                          “{enquiry.query}”
                        </p>
                        {enquiry.resolved_at && (
                          <p className="mt-1 text-[11px] text-slate-400">Resolved {formatDate(enquiry.resolved_at)}</p>
                        )}
                      </td>
                      <td className="td">
                        <span className={`badge ${enquiry.status === "open" ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-700"}`}>
                          {enquiry.status === "open" ? "Open" : "Resolved"}
                        </span>
                      </td>
                      <td className="td">
                        {enquiry.matched_product_name ? (
                          <p className="max-w-[200px] truncate text-xs font-semibold text-slate-700" title={enquiry.matched_product_name}>
                            {enquiry.matched_product_name}
                          </p>
                        ) : (
                          <span className="badge bg-rose-100 text-rose-700">No match</span>
                        )}
                      </td>
                      <td className="td">
                        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-500" title={enquiry.session_id}>
                          <UserRound size={12} /> {enquiry.session_id ? `${enquiry.session_id.slice(0, 10)}…` : "—"}
                        </span>
                      </td>
                      <td className="td whitespace-nowrap text-xs text-slate-500">{formatDate(enquiry.created_at)}</td>
                      <td className="td text-right">
                        {enquiry.status === "open" ? (
                          <button
                            type="button"
                            onClick={() => updateStatus(enquiry, "resolved")}
                            disabled={busyId === enquiry.id}
                            className="btn btn-dark btn-sm"
                          >
                            <CheckCircle2 size={14} /> Mark resolved
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => updateStatus(enquiry, "open")}
                            disabled={busyId === enquiry.id}
                            className="btn btn-outline btn-sm"
                          >
                            <RotateCcw size={14} /> Reopen
                          </button>
                        )}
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
    </div>
  );
}
