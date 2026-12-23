import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  Download,
  IndianRupee,
  Package,
  Pencil,
  Plus,
  Power,
  Search,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { EmptyState, ErrorBanner, Pagination, Spinner } from "../../components/ui";
import ProductFormModal from "../../components/admin/ProductFormModal";
import PriceModal from "../../components/admin/PriceModal";
import StockModal from "../../components/admin/StockModal";
import BulkUploadModal from "../../components/admin/BulkUploadModal";
import { api, apiError } from "../../lib/api";
import { formatDate, formatINR } from "../../lib/format";
import { PRODUCT_STATUSES } from "../../lib/constants";
import { downloadFile } from "../../lib/download";

const PAGE_SIZE = 10;

export default function Products() {
  const [categories, setCategories] = useState([]);
  const [searchInput, setSearchInput] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const [categoryId, setCategoryId] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [priceProduct, setPriceProduct] = useState(null);
  const [stockProduct, setStockProduct] = useState(null);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [toast, setToast] = useState(null);
  const toastTimer = useRef(null);

  const notify = useCallback((type, message) => {
    setToast({ type, message });
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 4000);
  }, []);

  useEffect(() => () => clearTimeout(toastTimer.current), []);

  const loadCategories = useCallback(async () => {
    try {
      const response = await api.get("/admin/categories");
      setCategories(response.data || []);
    } catch {
      // The product list error banner covers connectivity problems
    }
  }, []);

  useEffect(() => {
    loadCategories();
  }, [loadCategories]);

  // debounce search input
  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(searchInput.trim());
      setPage(1);
    }, 350);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const refresh = useCallback(() => setReloadKey((k) => k + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    const params = { page, page_size: PAGE_SIZE, status };
    if (q) params.q = q;
    if (categoryId) params.category_id = categoryId;
    api
      .get("/admin/products", { params })
      .then((response) => {
        if (cancelled) return;
        setData(response.data);
        // If a delete/update empties the last page, step back one page
        if (response.data.items.length === 0 && response.data.page > 1) {
          setPage(response.data.page - 1);
        }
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
  }, [page, q, status, categoryId, reloadKey]);

  const openCreate = () => {
    setEditing(null);
    setFormOpen(true);
  };

  const openEdit = (product) => {
    setEditing(product);
    setFormOpen(true);
  };

  const toggleActive = async (product) => {
    const activating = !product.is_active;
    if (!activating && !window.confirm(`Deactivate "${product.name}"? It will be hidden from the store and chatbot.`)) return;
    setBusyId(product.id);
    try {
      await api.post(`/admin/products/${product.id}/${activating ? "activate" : "deactivate"}`);
      notify("success", `${product.part_number} ${activating ? "activated" : "deactivated"}.`);
      refresh();
    } catch (err) {
      notify("error", apiError(err, "Could not change product status."));
    } finally {
      setBusyId(null);
    }
  };

  const removeProduct = async (product) => {
    const message = product.is_active
      ? `Deactivate "${product.name}"? It will be hidden from the store and chatbot.`
      : `Permanently delete "${product.name}"? This cannot be undone. Products that were ever ordered cannot be deleted.`;
    if (!window.confirm(message)) return;
    setBusyId(product.id);
    try {
      await api.delete(`/admin/products/${product.id}`, {
        params: product.is_active ? {} : { permanent: true },
      });
      notify("success", product.is_active ? "Product deactivated." : "Product permanently deleted.");
      refresh();
    } catch (err) {
      notify("error", apiError(err, "Could not delete the product."));
    } finally {
      setBusyId(null);
    }
  };

  const exportCsv = async () => {
    setExporting(true);
    try {
      await downloadFile("/admin/products/export", "products.csv");
      notify("success", "Product catalogue exported as CSV.");
    } catch (err) {
      notify("error", apiError(err, "Export failed."));
    } finally {
      setExporting(false);
    }
  };

  const hasFilters = Boolean(q || categoryId || status !== "all");
  const clearFilters = () => {
    setSearchInput("");
    setQ("");
    setCategoryId("");
    setStatus("all");
    setPage(1);
  };

  return (
    <div className="space-y-5">
      {/* Toast */}
      {toast && (
        <div
          role="status"
          className={`fixed bottom-5 left-1/2 z-[70] flex max-w-[92vw] -translate-x-1/2 items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white shadow-2xl ${
            toast.type === "error" ? "bg-rose-600" : "bg-slate-900"
          }`}
        >
          {toast.type === "error" ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} className="text-emerald-400" />}
          <span>{toast.message}</span>
          <button type="button" onClick={() => setToast(null)} aria-label="Dismiss" className="ml-1 rounded p-0.5 hover:bg-white/10">
            <X size={14} />
          </button>
        </div>
      )}

      {/* Toolbar */}
      <div className="card p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="grid flex-1 gap-2.5 sm:grid-cols-[1fr_170px_170px]">
            <div className="relative">
              <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="Search name, part number or brand…"
                aria-label="Search products"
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
            <select
              value={categoryId}
              onChange={(event) => {
                setCategoryId(event.target.value);
                setPage(1);
              }}
              aria-label="Filter by category"
              className="input"
            >
              <option value="">All categories</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
            <select
              value={status}
              onChange={(event) => {
                setStatus(event.target.value);
                setPage(1);
              }}
              aria-label="Filter by status"
              className="input"
            >
              {PRODUCT_STATUSES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={exportCsv} disabled={exporting} className="btn btn-outline btn-sm">
              <Download size={14} /> {exporting ? "Exporting…" : "Export CSV"}
            </button>
            <button type="button" onClick={() => setBulkOpen(true)} className="btn btn-outline btn-sm">
              <Upload size={14} /> Bulk upload
            </button>
            <button type="button" onClick={openCreate} className="btn-primary btn-sm">
              <Plus size={15} /> Add product
            </button>
          </div>
        </div>

        {hasFilters && (
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span>
              {data.total} product{data.total === 1 ? "" : "s"} match your filters
            </span>
            <button type="button" onClick={clearFilters} className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-300">
              <X size={12} /> Clear filters
            </button>
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} onRetry={refresh} />}

      {/* Table */}
      <div className="card overflow-hidden">
        {loading && data.items.length === 0 ? (
          <Spinner label="Loading products…" className="py-20" />
        ) : data.items.length === 0 ? (
          <EmptyState
            icon={Package}
            title={hasFilters ? "No products match these filters" : "No products yet"}
            hint={hasFilters ? "Try a different search or clear the filters." : "Add your first product or bulk upload a CSV."}
            action={
              hasFilters ? (
                <button type="button" onClick={clearFilters} className="btn btn-outline btn-sm">
                  Clear filters
                </button>
              ) : (
                <button type="button" onClick={openCreate} className="btn-primary btn-sm">
                  <Plus size={14} /> Add product
                </button>
              )
            }
          />
        ) : (
          <>
            <div className={`overflow-x-auto transition-opacity ${loading ? "opacity-60" : ""}`}>
              <table className="w-full min-w-[980px]">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="th">Product</th>
                    <th className="th">Category</th>
                    <th className="th">Selling / Purchase</th>
                    <th className="th">Stock</th>
                    <th className="th">Status</th>
                    <th className="th">Updated</th>
                    <th className="th text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((product) => (
                    <tr key={product.id} className="align-middle hover:bg-slate-50/70">
                      <td className="td">
                        <div className="flex items-center gap-3">
                          <img
                            src={product.image_url || "/static/products/generic.svg"}
                            alt=""
                            className="h-11 w-14 shrink-0 rounded-lg bg-slate-100 object-cover"
                            loading="lazy"
                            onError={(event) => {
                              event.currentTarget.src = "/static/products/generic.svg";
                            }}
                          />
                          <div className="min-w-0">
                            <p className="max-w-[260px] truncate font-semibold text-slate-900" title={product.name}>
                              {product.name}
                            </p>
                            <p className="text-xs text-slate-500">
                              <span className="font-mono">{product.part_number}</span>
                              {product.brand ? ` · ${product.brand}` : ""}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="td whitespace-nowrap text-xs">{product.category_name}</td>
                      <td className="td whitespace-nowrap">
                        <p className="font-bold text-slate-900">{formatINR(product.selling_price)}</p>
                        <p className="text-[11px] text-slate-500">Cost {formatINR(product.purchase_price)}</p>
                      </td>
                      <td className="td whitespace-nowrap">
                        <span
                          className={`badge ${
                            product.stock === 0
                              ? "bg-rose-100 text-rose-700"
                              : product.low_stock
                              ? "bg-amber-100 text-amber-800"
                              : "bg-emerald-100 text-emerald-700"
                          }`}
                        >
                          {product.stock === 0 ? "Out of stock" : `${product.stock} units`}
                        </span>
                        <p className="mt-0.5 text-[11px] text-slate-400">Alert at ≤ {product.min_stock_alert}</p>
                      </td>
                      <td className="td">
                        <span className={`badge ${product.is_active ? "bg-emerald-100 text-emerald-700" : "bg-slate-200 text-slate-600"}`}>
                          {product.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td className="td whitespace-nowrap text-xs text-slate-500">{formatDate(product.updated_at, false)}</td>
                      <td className="td">
                        <div className="flex items-center justify-end gap-1">
                          <button
                            type="button"
                            onClick={() => openEdit(product)}
                            title="Edit product"
                            aria-label={`Edit ${product.name}`}
                            className="rounded-lg p-2 text-slate-500 transition hover:bg-slate-200 hover:text-slate-900"
                          >
                            <Pencil size={15} />
                          </button>
                          <button
                            type="button"
                            onClick={() => setPriceProduct(product)}
                            title="Update price"
                            aria-label={`Update price for ${product.name}`}
                            className="rounded-lg p-2 text-amber-600 transition hover:bg-amber-100 hover:text-amber-800"
                          >
                            <IndianRupee size={15} />
                          </button>
                          <button
                            type="button"
                            onClick={() => setStockProduct(product)}
                            title="Update stock"
                            aria-label={`Update stock for ${product.name}`}
                            className="rounded-lg p-2 text-sky-600 transition hover:bg-sky-100 hover:text-sky-800"
                          >
                            <Boxes size={15} />
                          </button>
                          <button
                            type="button"
                            onClick={() => toggleActive(product)}
                            disabled={busyId === product.id}
                            title={product.is_active ? "Deactivate" : "Activate"}
                            aria-label={product.is_active ? `Deactivate ${product.name}` : `Activate ${product.name}`}
                            className={`rounded-lg p-2 transition disabled:opacity-40 ${
                              product.is_active
                                ? "text-slate-500 hover:bg-slate-200 hover:text-slate-900"
                                : "text-emerald-600 hover:bg-emerald-100 hover:text-emerald-800"
                            }`}
                          >
                            <Power size={15} />
                          </button>
                          <button
                            type="button"
                            onClick={() => removeProduct(product)}
                            disabled={busyId === product.id}
                            title={product.is_active ? "Deactivate" : "Delete permanently"}
                            aria-label={`Delete ${product.name}`}
                            className="rounded-lg p-2 text-slate-400 transition hover:bg-rose-100 hover:text-rose-700 disabled:opacity-40"
                          >
                            <Trash2 size={15} />
                          </button>
                        </div>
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
        Tip: As soon as you update a price or stock, the chatbot shows customers the new data. Inactive products are
        hidden from both the store and the chatbot.
      </p>

      {/* Modals */}
      <ProductFormModal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        product={editing}
        categories={categories}
        onCategoriesChanged={loadCategories}
        onSaved={(saved, wasEdit) => {
          notify("success", wasEdit ? `${saved.part_number} updated.` : `${saved.part_number} created.`);
          loadCategories();
          refresh();
        }}
      />
      <PriceModal
        open={Boolean(priceProduct)}
        onClose={() => setPriceProduct(null)}
        product={priceProduct}
        onSaved={(saved) => {
          notify("success", `${saved.part_number} price updated to ${formatINR(saved.selling_price)}.`);
          refresh();
        }}
      />
      <StockModal
        open={Boolean(stockProduct)}
        onClose={() => setStockProduct(null)}
        product={stockProduct}
        defaultMode="in"
        onSaved={(saved) => {
          notify("success", `${saved.part_number} stock is now ${saved.stock} units.`);
          refresh();
        }}
      />
      <BulkUploadModal
        open={bulkOpen}
        onClose={() => setBulkOpen(false)}
        onUploaded={(result) => {
          notify("success", `Bulk upload done: ${result.created} created, ${result.updated} updated, ${result.skipped} skipped.`);
          loadCategories();
          refresh();
        }}
      />
    </div>
  );
}
