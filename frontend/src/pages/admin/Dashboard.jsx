import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Boxes,
  CheckCircle2,
  Clock,
  ClipboardList,
  IndianRupee,
  MessageSquareWarning,
  Package,
  RefreshCw,
  TrendingUp,
  Users,
} from "lucide-react";
import { EmptyState, ErrorBanner, Spinner, StatCard, StatusBadge } from "../../components/ui";
import { api, apiError } from "../../lib/api";
import { formatDay, formatINR } from "../../lib/format";

function SalesBars({ points }) {
  const max = Math.max(1, ...points.map((p) => p.revenue));
  return (
    <div className="flex h-48 items-end gap-1.5 sm:gap-2">
      {points.map((point) => {
        const height = point.revenue > 0 ? Math.max(6, Math.round((point.revenue / max) * 100)) : 2;
        return (
          <div key={point.date} className="group flex h-full flex-1 flex-col items-center justify-end gap-1.5">
            <div className="relative flex w-full flex-1 items-end justify-center">
              <div
                className={`w-full max-w-[34px] rounded-t-md transition ${
                  point.revenue > 0 ? "bg-amber-400 group-hover:bg-amber-500" : "bg-slate-200"
                }`}
                style={{ height: `${height}%` }}
                title={`${formatDay(point.date)}: ${formatINR(point.revenue)} · ${point.orders} order(s)`}
              />
              {point.revenue > 0 && (
                <span className="pointer-events-none absolute -top-7 hidden whitespace-nowrap rounded-md bg-slate-900 px-1.5 py-0.5 text-[10px] font-semibold text-white group-hover:block">
                  {formatINR(point.revenue)}
                </span>
              )}
            </div>
            <span className="text-[10px] font-medium text-slate-500">{formatDay(point.date)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    Promise.all([api.get("/admin/dashboard/stats"), api.get("/admin/dashboard/analytics", { params: { days: 14 } })])
      .then(([statsRes, analyticsRes]) => {
        if (cancelled) return;
        setStats(statsRes.data);
        setAnalytics(analyticsRes.data);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load dashboard data."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const refresh = useCallback(() => setReloadKey((k) => k + 1), []);

  if (loading && !stats) return <Spinner label="Loading dashboard…" className="py-24" />;
  if (error && !stats) return <ErrorBanner message={error} onRetry={refresh} />;
  if (!stats) return null;

  const recentOrders = analytics?.recent_orders || [];
  const lowStock = analytics?.low_stock || [];
  const topProducts = analytics?.top_products || [];
  const salesByDay = analytics?.sales_by_day || [];
  const periodRevenue = salesByDay.reduce((sum, point) => sum + point.revenue, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-500">
          Live snapshot — stock is reserved when an order is <span className="font-semibold text-slate-700">confirmed</span>.
        </p>
        <button type="button" onClick={refresh} className="btn btn-outline btn-sm" disabled={loading}>
          <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={refresh} />}

      {/* Primary KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total Sales"
          value={formatINR(stats.total_sales)}
          hint="All non-cancelled orders"
          icon={IndianRupee}
          tone="emerald"
        />
        <StatCard label="Total Orders" value={stats.total_orders} hint={`${stats.cancelled_orders} cancelled`} icon={ClipboardList} tone="indigo" />
        <StatCard label="Pending Orders" value={stats.pending_orders} hint="Need action: new → dispatched" icon={Clock} tone="amber" />
        <StatCard label="Completed Orders" value={stats.completed_orders} hint="Delivered to customer" icon={CheckCircle2} tone="emerald" />
      </div>

      {/* Secondary KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total Products" value={stats.total_products} hint={`${stats.total_inventory} units in stock`} icon={Package} tone="slate" />
        <StatCard
          label="Low Stock Alerts"
          value={stats.low_stock_products}
          hint="At or below minimum alert level"
          icon={AlertTriangle}
          tone={stats.low_stock_products > 0 ? "rose" : "slate"}
        />
        <StatCard label="Customers" value={stats.total_customers} hint="Placed at least one order" icon={Users} tone="sky" />
        <StatCard
          label="New Enquiries"
          value={stats.new_enquiries}
          hint="Unresolved chatbot questions"
          icon={MessageSquareWarning}
          tone={stats.new_enquiries > 0 ? "amber" : "slate"}
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        {/* Sales chart */}
        <div className="card p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
                <BarChart3 size={17} className="text-amber-500" /> Sales — last 14 days
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">Revenue from non-cancelled orders (by order date).</p>
            </div>
            <div className="text-right">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Period revenue</p>
              <p className="text-xl font-extrabold text-slate-900">{formatINR(periodRevenue)}</p>
            </div>
          </div>
          <div className="mt-5">
            <SalesBars points={salesByDay} />
          </div>
        </div>

        {/* Low stock */}
        <div className="card flex flex-col overflow-hidden">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <AlertTriangle size={17} className="text-rose-500" /> Low stock
            </h2>
            <Link to="/admin/inventory" className="text-xs font-semibold text-amber-700 hover:underline">
              Manage inventory →
            </Link>
          </div>
          {lowStock.length === 0 ? (
            <EmptyState icon={Boxes} title="All stocked up" hint="No products are at or below their alert level." />
          ) : (
            <ul className="thin-scroll max-h-[290px] flex-1 divide-y divide-slate-100 overflow-y-auto">
              {lowStock.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 px-5 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">{item.name}</p>
                    <p className="text-[11px] text-slate-500">
                      <span className="font-mono">{item.part_number}</span> · {item.category_name}
                    </p>
                  </div>
                  <span
                    className={`badge shrink-0 ${
                      item.stock === 0 ? "bg-rose-100 text-rose-700" : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {item.stock === 0 ? "Out of stock" : `${item.stock} left`}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        {/* Recent orders */}
        <div className="card overflow-hidden">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <ClipboardList size={17} className="text-amber-500" /> Recent orders
            </h2>
            <Link to="/admin/orders" className="inline-flex items-center gap-1 text-xs font-semibold text-amber-700 hover:underline">
              View all <ArrowRight size={12} />
            </Link>
          </div>
          {recentOrders.length === 0 ? (
            <EmptyState
              icon={ClipboardList}
              title="No orders yet"
              hint="Orders placed through the customer chatbot will appear here."
              action={
                <Link to="/" className="btn btn-dark btn-sm">
                  Open storefront
                </Link>
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Order</th>
                    <th className="th">Customer</th>
                    <th className="th">Status</th>
                    <th className="th text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {recentOrders.map((order) => (
                    <tr key={order.id} className="hover:bg-slate-50">
                      <td className="td font-mono text-xs font-semibold text-slate-900">{order.order_number}</td>
                      <td className="td">
                        <p className="font-semibold text-slate-800">{order.customer_name}</p>
                        <p className="text-xs text-slate-500">{order.mobile}</p>
                      </td>
                      <td className="td">
                        <StatusBadge status={order.status} />
                      </td>
                      <td className="td text-right font-bold text-slate-900">{formatINR(order.total_amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Top products */}
        <div className="card overflow-hidden">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <TrendingUp size={17} className="text-emerald-500" /> Top products
            </h2>
            <Link to="/admin/reports" className="text-xs font-semibold text-amber-700 hover:underline">
              Reports →
            </Link>
          </div>
          {topProducts.length === 0 ? (
            <EmptyState icon={TrendingUp} title="No sales yet" hint="Deliver or confirm orders to see best-sellers." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {topProducts.slice(0, 5).map((item, index) => (
                <li key={item.product_id} className="flex items-center gap-3 px-5 py-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-bold text-amber-400">
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-900">{item.name}</p>
                    <p className="text-[11px] text-slate-500">
                      <span className="font-mono">{item.part_number}</span> · {item.quantity_sold} sold
                    </p>
                  </div>
                  <span className="shrink-0 text-sm font-bold text-slate-900">{formatINR(item.revenue)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Quick actions */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { to: "/admin/products", icon: Package, title: "Add / edit products", text: "Prices, stock, compatibility" },
          { to: "/admin/inventory", icon: Boxes, title: "Adjust inventory", text: "Stock in/out with reasons" },
          { to: "/admin/orders", icon: ClipboardList, title: "Process orders", text: "Confirm, pack, dispatch" },
          { to: "/admin/enquiries", icon: MessageSquareWarning, title: "Answer enquiries", text: "Unmatched customer requests" },
        ].map((action) => (
          <Link
            key={action.to}
            to={action.to}
            className="card group flex items-center gap-3 p-4 transition hover:-translate-y-0.5 hover:border-amber-300 hover:shadow-md"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-amber-400 transition group-hover:bg-amber-400 group-hover:text-slate-950">
              <action.icon size={18} />
            </span>
            <div className="min-w-0">
              <p className="text-sm font-bold text-slate-900">{action.title}</p>
              <p className="text-xs text-slate-500">{action.text}</p>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
