import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Boxes,
  IndianRupee,
  Layers,
  Package,
  PieChart,
  RefreshCw,
  ShoppingCart,
  TrendingUp,
} from "lucide-react";
import { EmptyState, ErrorBanner, Spinner, StatCard, StatusBadge } from "../../components/ui";
import { api, apiError } from "../../lib/api";
import { formatDay, formatINR } from "../../lib/format";
import { STATUS_LABELS } from "../../lib/constants";

const RANGES = [7, 14, 30, 90];

function SalesChart({ points }) {
  const max = Math.max(1, ...points.map((p) => p.revenue));
  const labelEvery = points.length > 20 ? 5 : points.length > 10 ? 2 : 1;
  return (
    <div>
      <div className="flex h-56 items-end gap-1">
        {points.map((point, index) => {
          const height = point.revenue > 0 ? Math.max(5, Math.round((point.revenue / max) * 100)) : 1.5;
          const showLabel = index % labelEvery === 0 || index === points.length - 1;
          return (
            <div key={point.date} className="group flex h-full flex-1 flex-col items-center justify-end gap-1.5">
              <div className="relative flex w-full flex-1 items-end justify-center">
                <div
                  className={`w-full max-w-[26px] rounded-t transition ${
                    point.revenue > 0 ? "bg-amber-400 group-hover:bg-amber-500" : "bg-slate-200"
                  }`}
                  style={{ height: `${height}%` }}
                />
                <span className="pointer-events-none absolute -top-7 z-10 hidden whitespace-nowrap rounded-md bg-slate-900 px-1.5 py-0.5 text-[10px] font-semibold text-white group-hover:block">
                  {formatINR(point.revenue)} · {point.orders} order(s)
                </span>
              </div>
              <span className="h-3 text-[9px] font-medium text-slate-500">{showLabel ? formatDay(point.date) : ""}</span>
            </div>
          );
        })}
      </div>
      <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
        <span>{formatDay(points[0]?.date)}</span>
        <span>Peak day: {formatINR(max)}</span>
        <span>{formatDay(points[points.length - 1]?.date)}</span>
      </div>
    </div>
  );
}

function BarRow({ label, sublabel, value, max, display, tone = "bg-amber-400" }) {
  const width = max > 0 ? Math.max(2, Math.round((value / max) * 100)) : 0;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <p className="min-w-0 truncate font-semibold text-slate-800" title={label}>
          {label}
          {sublabel && <span className="ml-1.5 text-xs font-normal text-slate-500">{sublabel}</span>}
        </p>
        <p className="shrink-0 font-bold text-slate-900">{display}</p>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full rounded-full ${tone}`} style={{ width: `${width}%` }} />
      </div>
    </div>
  );
}

export default function Reports() {
  const [days, setDays] = useState(14);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    api
      .get("/admin/dashboard/analytics", { params: { days } })
      .then((response) => {
        if (!cancelled) setAnalytics(response.data);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load analytics."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [days, reloadKey]);

  if (loading && !analytics) return <Spinner label="Crunching numbers…" className="py-24" />;
  if (error && !analytics) return <ErrorBanner message={error} onRetry={() => setReloadKey((k) => k + 1)} />;
  if (!analytics) return null;

  const salesByDay = analytics.sales_by_day || [];
  const periodRevenue = salesByDay.reduce((sum, point) => sum + point.revenue, 0);
  const periodOrders = salesByDay.reduce((sum, point) => sum + point.orders, 0);
  const avgOrder = periodOrders > 0 ? periodRevenue / periodOrders : 0;

  const topProducts = analytics.top_products || [];
  const maxTopQty = Math.max(1, ...topProducts.map((p) => p.quantity_sold));
  const categories = analytics.category_sales || [];
  const maxCategoryRevenue = Math.max(1, ...categories.map((c) => c.revenue));
  const statuses = analytics.status_breakdown || [];
  const maxStatusCount = Math.max(1, ...statuses.map((s) => s.count));
  const totalStatusCount = statuses.reduce((sum, s) => sum + s.count, 0);

  return (
    <div className="space-y-6">
      <div className="card flex flex-wrap items-center justify-between gap-3 p-4">
        <div>
          <h2 className="text-sm font-bold text-slate-900">Reporting period</h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Revenue and order counts are based on the order date of non-cancelled orders (last {analytics.days} days).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-xl bg-slate-100 p-1">
            {RANGES.map((range) => (
              <button
                key={range}
                type="button"
                onClick={() => setDays(range)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                  days === range ? "bg-slate-900 text-white shadow-sm" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {range} days
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setReloadKey((k) => k + 1)}
            disabled={loading}
            className="btn btn-outline btn-sm"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => setReloadKey((k) => k + 1)} />}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label={`Revenue (${analytics.days}d)`} value={formatINR(periodRevenue)} hint="Non-cancelled orders" icon={IndianRupee} tone="emerald" />
        <StatCard label={`Orders (${analytics.days}d)`} value={periodOrders} hint={`${analytics.status_breakdown.reduce((s, x) => s + (x.status === "cancelled" ? x.count : 0), 0)} cancelled overall`} icon={ShoppingCart} tone="indigo" />
        <StatCard label="Avg. order value" value={formatINR(avgOrder)} hint="Period revenue ÷ period orders" icon={TrendingUp} tone="amber" />
        <StatCard label="Products sold (units)" value={topProducts.reduce((sum, p) => sum + p.quantity_sold, 0)} hint="Across all products in period" icon={Package} tone="sky" />
      </div>

      {/* Sales trend */}
      <div className="card p-5">
        <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <BarChart3 size={17} className="text-amber-500" /> Daily sales
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">Hover a bar for revenue and order count.</p>
          </div>
        </div>
        <SalesChart points={salesByDay} />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        {/* Top products */}
        <div className="card overflow-hidden">
          <div className="border-b border-slate-100 px-5 py-4">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <TrendingUp size={17} className="text-emerald-500" /> Top products by units sold
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">Top 5 by revenue · all non-cancelled orders</p>
          </div>
          {topProducts.length === 0 ? (
            <EmptyState icon={TrendingUp} title="No product sales in this period" hint="Confirm or deliver orders to see reports." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">#</th>
                    <th className="th">Product</th>
                    <th className="th text-right">Units sold</th>
                    <th className="th text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {topProducts.map((item, index) => (
                    <tr key={item.product_id} className="hover:bg-slate-50/70">
                      <td className="td font-bold text-slate-400">{index + 1}</td>
                      <td className="td">
                        <p className="max-w-[220px] truncate font-semibold text-slate-900" title={item.name}>
                          {item.name}
                        </p>
                        <p className="font-mono text-[11px] text-slate-500">{item.part_number}</p>
                        <div className="mt-1.5 h-1.5 w-full max-w-[200px] overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-full rounded-full bg-emerald-400"
                            style={{ width: `${Math.max(4, Math.round((item.quantity_sold / maxTopQty) * 100))}%` }}
                          />
                        </div>
                      </td>
                      <td className="td text-right font-bold text-slate-900">{item.quantity_sold}</td>
                      <td className="td text-right font-bold text-slate-900">{formatINR(item.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="space-y-6">
          {/* Category sales */}
          <div className="card p-5">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Layers size={17} className="text-sky-500" /> Revenue by category
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">All non-cancelled orders</p>
            {categories.length === 0 ? (
              <EmptyState icon={Layers} title="No category sales yet" hint="The category-wise breakdown will appear here once there are sales." />
            ) : (
              <div className="mt-4 space-y-3.5">
                {categories.map((category) => (
                  <BarRow
                    key={category.category}
                    label={category.category}
                    sublabel={`· ${category.quantity_sold} units`}
                    value={category.revenue}
                    max={maxCategoryRevenue}
                    display={formatINR(category.revenue)}
                    tone="bg-sky-400"
                  />
                ))}
              </div>
            )}
          </div>

          {/* Status breakdown */}
          <div className="card p-5">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <PieChart size={17} className="text-violet-500" /> Orders by status (all time)
            </h2>
            {totalStatusCount === 0 ? (
              <EmptyState icon={PieChart} title="No orders yet" hint="The status breakdown will appear after orders are created." />
            ) : (
              <div className="mt-4 space-y-3">
                {statuses.map((item) => (
                  <div key={item.status} className="flex items-center gap-3">
                    <div className="w-24 shrink-0">
                      <StatusBadge status={item.status} />
                    </div>
                    <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full ${item.status === "cancelled" ? "bg-rose-400" : item.status === "delivered" ? "bg-emerald-400" : "bg-violet-400"}`}
                        style={{ width: `${Math.max(2, Math.round((item.count / maxStatusCount) * 100))}%` }}
                      />
                    </div>
                    <span className="w-16 shrink-0 text-right text-sm font-bold text-slate-900">
                      {item.count}
                      <span className="ml-1 text-xs font-normal text-slate-500">
                        ({totalStatusCount ? Math.round((item.count / totalStatusCount) * 100) : 0}%)
                      </span>
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Low stock */}
      <div className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <AlertTriangle size={17} className="text-rose-500" /> Low stock report
          </h2>
          <span className="text-xs text-slate-500">Most critical items first · stock ≤ min alert level</span>
        </div>
        {analytics.low_stock.length === 0 ? (
          <EmptyState icon={Boxes} title="No low-stock products" hint="All products are above their minimum level." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px]">
              <thead className="bg-slate-50">
                <tr>
                  <th className="th">Product</th>
                  <th className="th">Category</th>
                  <th className="th text-right">Stock</th>
                  <th className="th text-right">Min alert</th>
                  <th className="th">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {analytics.low_stock.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="td">
                      <p className="max-w-[300px] truncate font-semibold text-slate-900" title={item.name}>
                        {item.name}
                      </p>
                      <p className="font-mono text-[11px] text-slate-500">{item.part_number}</p>
                    </td>
                    <td className="td text-xs">{item.category_name}</td>
                    <td className="td text-right font-bold">{item.stock}</td>
                    <td className="td text-right text-slate-500">{item.min_stock_alert}</td>
                    <td className="td">
                      <span className={`badge ${item.stock === 0 ? "bg-rose-100 text-rose-700" : "bg-amber-100 text-amber-800"}`}>
                        {item.stock === 0 ? "Out of stock" : "Low stock"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Recent orders */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-base font-bold text-slate-900">Latest orders</h2>
        </div>
        {analytics.recent_orders.length === 0 ? (
          <EmptyState icon={ShoppingCart} title="No orders yet" hint="Orders are created through the chatbot." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px]">
              <thead className="bg-slate-50">
                <tr>
                  <th className="th">Order</th>
                  <th className="th">Customer</th>
                  <th className="th">Status</th>
                  <th className="th">Delivery</th>
                  <th className="th text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {analytics.recent_orders.map((order) => (
                  <tr key={order.id} className="hover:bg-slate-50/70">
                    <td className="td font-mono text-xs font-semibold text-slate-900">{order.order_number}</td>
                    <td className="td">
                      <p className="font-semibold text-slate-800">{order.customer_name}</p>
                      <p className="text-xs text-slate-500">{order.mobile}</p>
                    </td>
                    <td className="td">
                      <StatusBadge status={order.status} />
                    </td>
                    <td className="td text-xs">{order.delivery_type === "pickup" ? "Pickup" : "Delivery"}</td>
                    <td className="td text-right font-bold text-slate-900">{formatINR(order.total_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <p className="text-xs text-slate-500">
        Note: Cancelled orders are not counted in revenue or units. The status breakdown ({STATUS_LABELS.new.toLowerCase()} →{" "}
        {STATUS_LABELS.delivered.toLowerCase()}) is based on all-time orders.
      </p>
    </div>
  );
}
