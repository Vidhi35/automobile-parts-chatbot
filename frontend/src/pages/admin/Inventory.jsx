import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Boxes,
  PackageSearch,
  PlusCircle,
  Search,
  X,
} from "lucide-react";
import { EmptyState, ErrorBanner, Modal, Pagination, Spinner } from "../../components/ui";
import StockModal from "../../components/admin/StockModal";
import { api, apiError } from "../../lib/api";
import { formatDate } from "../../lib/format";
import { MOVEMENT_LABELS, MOVEMENT_STYLES } from "../../lib/constants";

const PAGE_SIZE = 12;

function ProductPicker({ open, onClose, onPick }) {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return undefined;
    setQuery("");
    setError("");
    let cancelled = false;
    setLoading(true);
    api
      .get("/admin/products", { params: { page_size: 8, status: "active" } })
      .then((response) => {
        if (!cancelled) setItems(response.data.items || []);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load products."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    const timer = setTimeout(() => {
      let cancelled = false;
      setLoading(true);
      setError("");
      api
        .get("/admin/products", { params: { page_size: 8, status: "active", q: query.trim() || undefined } })
        .then((response) => {
          if (!cancelled) setItems(response.data.items || []);
        })
        .catch((err) => {
          if (!cancelled) setError(apiError(err, "Could not search products."));
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }, 300);
    return () => clearTimeout(timer);
  }, [query, open]);

  return (
    <Modal open={open} onClose={onClose} title="Select a product to adjust stock" maxWidth="max-w-lg">
      <div className="relative">
        <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search by product name or part number…"
          aria-label="Search product"
          className="input pl-9"
          autoFocus
        />
      </div>
      {error && <div className="mt-3"><ErrorBanner message={error} /></div>}
      <div className="mt-3 max-h-80 overflow-y-auto thin-scroll">
        {loading && items.length === 0 ? (
          <Spinner label="Searching…" />
        ) : items.length === 0 ? (
          <EmptyState icon={PackageSearch} title="No products found" hint="Try a different name or part number." />
        ) : (
          <ul className="divide-y divide-slate-100">
            {items.map((product) => (
              <li key={product.id}>
                <button
                  type="button"
                  onClick={() => onPick(product)}
                  className="flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left transition hover:bg-slate-50"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">{product.name}</p>
                    <p className="text-xs text-slate-500">
                      <span className="font-mono">{product.part_number}</span> · {product.category_name}
                    </p>
                  </div>
                  <span
                    className={`badge shrink-0 ${
                      product.stock === 0
                        ? "bg-rose-100 text-rose-700"
                        : product.low_stock
                        ? "bg-amber-100 text-amber-800"
                        : "bg-emerald-100 text-emerald-700"
                    }`}
                  >
                    {product.stock} units
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}

export default function Inventory() {
  const [lowStock, setLowStock] = useState([]);
  const [lowLoading, setLowLoading] = useState(true);

  const [movements, setMovements] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const [movementType, setMovementType] = useState("");
  const [productFilter, setProductFilter] = useState(null); // {id, name, part_number}
  const [page, setPage] = useState(1);
  const [movLoading, setMovLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  const [pickerOpen, setPickerOpen] = useState(false);
  const [stockProduct, setStockProduct] = useState(null);
  const [stockMode, setStockMode] = useState("in");

  const refresh = useCallback(() => setReloadKey((k) => k + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLowLoading(true);
    api
      .get("/admin/inventory/low-stock")
      .then((response) => {
        if (!cancelled) setLowStock(response.data || []);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load low-stock products."));
      })
      .finally(() => {
        if (!cancelled) setLowLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  useEffect(() => {
    let cancelled = false;
    setMovLoading(true);
    const params = { page, page_size: PAGE_SIZE };
    if (movementType) params.movement_type = movementType;
    if (productFilter) params.product_id = productFilter.id;
    api
      .get("/admin/inventory/movements", { params })
      .then((response) => {
        if (!cancelled) setMovements(response.data);
      })
      .catch((err) => {
        if (!cancelled) setError(apiError(err, "Could not load inventory movements."));
      })
      .finally(() => {
        if (!cancelled) setMovLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [page, movementType, productFilter, reloadKey]);

  const openStock = (product, mode) => {
    setStockProduct(product);
    setStockMode(mode);
  };

  const outOfStock = lowStock.filter((p) => p.stock === 0).length;
  const lowOnly = lowStock.length - outOfStock;

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onRetry={refresh} />}

      {/* Summary strip */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="card flex items-center gap-3 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-rose-100 text-rose-700">
            <AlertTriangle size={19} />
          </span>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Out of stock</p>
            <p className="text-2xl font-extrabold text-slate-900">{outOfStock}</p>
          </div>
        </div>
        <div className="card flex items-center gap-3 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
            <Boxes size={19} />
          </span>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Low stock (above 0)</p>
            <p className="text-2xl font-extrabold text-slate-900">{lowOnly}</p>
          </div>
        </div>
        <div className="card flex items-center justify-between gap-3 p-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Quick action</p>
            <p className="mt-0.5 text-sm font-semibold text-slate-700">Adjust stock for any product</p>
          </div>
          <button type="button" onClick={() => setPickerOpen(true)} className="btn-dark btn-sm shrink-0">
            <PlusCircle size={15} /> Adjust stock
          </button>
        </div>
      </div>

      {/* Low stock table */}
      <div className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <AlertTriangle size={17} className="text-rose-500" /> Low stock alerts
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Products whose stock is at or below the minimum alert level (≤ min stock).
            </p>
          </div>
          <span className="badge bg-slate-100 text-slate-700">{lowStock.length} product(s)</span>
        </div>

        {lowLoading ? (
          <Spinner label="Checking stock levels…" />
        ) : lowStock.length === 0 ? (
          <EmptyState icon={Boxes} title="All stocked up!" hint="No products are at or below their minimum alert level." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px]">
              <thead className="bg-slate-50">
                <tr>
                  <th className="th">Product</th>
                  <th className="th">Category</th>
                  <th className="th">Stock</th>
                  <th className="th">Min alert</th>
                  <th className="th">Status</th>
                  <th className="th text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {lowStock.map((product) => (
                  <tr key={product.id} className="hover:bg-slate-50/70">
                    <td className="td">
                      <p className="max-w-[280px] truncate font-semibold text-slate-900" title={product.name}>
                        {product.name}
                      </p>
                      <p className="text-xs text-slate-500">
                        <span className="font-mono">{product.part_number}</span>
                        {product.brand ? ` · ${product.brand}` : ""}
                      </p>
                    </td>
                    <td className="td whitespace-nowrap text-xs">{product.category_name}</td>
                    <td className="td font-bold">{product.stock}</td>
                    <td className="td text-slate-500">{product.min_stock_alert}</td>
                    <td className="td">
                      <span className={`badge ${product.stock === 0 ? "bg-rose-100 text-rose-700" : "bg-amber-100 text-amber-800"}`}>
                        {product.stock === 0 ? "Out of stock" : "Low stock"}
                      </span>
                    </td>
                    <td className="td">
                      <div className="flex items-center justify-end gap-1.5">
                        <button type="button" onClick={() => openStock(product, "in")} className="btn btn-outline btn-sm">
                          <ArrowUpRight size={14} /> Stock in
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setProductFilter({ id: product.id, name: product.name, part_number: product.part_number });
                            setPage(1);
                          }}
                          className="btn btn-ghost btn-sm"
                        >
                          View ledger
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Movement ledger */}
      <div className="card overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">Inventory movement ledger</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Every stock change — manual adjustment, order confirmation and cancellation — is recorded here.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {productFilter && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white">
                {productFilter.part_number}
                <button
                  type="button"
                  onClick={() => {
                    setProductFilter(null);
                    setPage(1);
                  }}
                  aria-label="Remove product filter"
                  className="rounded-full p-0.5 hover:bg-white/20"
                >
                  <X size={12} />
                </button>
              </span>
            )}
            <select
              value={movementType}
              onChange={(event) => {
                setMovementType(event.target.value);
                setPage(1);
              }}
              aria-label="Filter by movement type"
              className="input w-auto"
            >
              <option value="">All movement types</option>
              {Object.entries(MOVEMENT_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {movLoading && movements.items.length === 0 ? (
          <Spinner label="Loading ledger…" />
        ) : movements.items.length === 0 ? (
          <EmptyState icon={Boxes} title="No stock movements found" hint="Adjustments and order activity will appear here." />
        ) : (
          <>
            <div className={`overflow-x-auto transition-opacity ${movLoading ? "opacity-60" : ""}`}>
              <table className="w-full min-w-[900px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Date</th>
                    <th className="th">Product</th>
                    <th className="th">Type</th>
                    <th className="th text-right">Change</th>
                    <th className="th">Reason</th>
                    <th className="th">Reference</th>
                    <th className="th">By</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {movements.items.map((movement) => (
                    <tr key={movement.id} className="hover:bg-slate-50/70">
                      <td className="td whitespace-nowrap text-xs text-slate-500">{formatDate(movement.created_at)}</td>
                      <td className="td">
                        <p className="max-w-[240px] truncate font-semibold text-slate-900" title={movement.product_name}>
                          {movement.product_name}
                        </p>
                        <p className="font-mono text-[11px] text-slate-500">{movement.part_number}</p>
                      </td>
                      <td className="td">
                        <span className={`badge ${MOVEMENT_STYLES[movement.movement_type] || "bg-slate-100 text-slate-700"}`}>
                          {MOVEMENT_LABELS[movement.movement_type] || movement.movement_type}
                        </span>
                      </td>
                      <td className="td text-right">
                        <span
                          className={`inline-flex items-center gap-0.5 font-bold ${
                            movement.change > 0 ? "text-emerald-700" : "text-rose-600"
                          }`}
                        >
                          {movement.change > 0 ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
                          {movement.change > 0 ? "+" : ""}
                          {movement.change}
                        </span>
                      </td>
                      <td className="td max-w-[220px] truncate text-xs" title={movement.reason}>
                        {movement.reason || "—"}
                      </td>
                      <td className="td whitespace-nowrap font-mono text-[11px] text-slate-500">{movement.reference || "—"}</td>
                      <td className="td whitespace-nowrap text-xs text-slate-500">{movement.created_by_name || "System"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={movements.page} pages={movements.pages} total={movements.total} onChange={setPage} />
          </>
        )}
      </div>

      {/* Modals */}
      <ProductPicker
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        onPick={(product) => {
          setPickerOpen(false);
          openStock(product, "in");
        }}
      />
      <StockModal
        open={Boolean(stockProduct)}
        onClose={() => setStockProduct(null)}
        product={stockProduct}
        defaultMode={stockMode}
        onSaved={() => refresh()}
      />
    </div>
  );
}
