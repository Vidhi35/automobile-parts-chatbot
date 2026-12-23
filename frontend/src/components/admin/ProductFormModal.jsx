import { useEffect, useState } from "react";
import { Loader2, Plus, Save, Trash2, X } from "lucide-react";
import { Modal } from "../ui";
import { api, apiError } from "../../lib/api";

const EMPTY_COMPAT = { vehicle_company: "", vehicle_model: "", year_from: "", year_to: "", notes: "" };

const EMPTY_FORM = {
  name: "",
  part_number: "",
  brand: "",
  category_id: "",
  category_name: "",
  purchase_price: "",
  selling_price: "",
  stock: "0",
  min_stock_alert: "5",
  description: "",
  image_url: "",
  is_active: true,
  compatibility: [],
};

function toForm(product, categories) {
  if (!product) return { ...EMPTY_FORM, compatibility: [] };
  const categoryExists = categories.some((c) => c.id === product.category_id);
  return {
    name: product.name || "",
    part_number: product.part_number || "",
    brand: product.brand || "",
    category_id: categoryExists ? String(product.category_id) : "__new__",
    category_name: categoryExists ? "" : product.category_name || "",
    purchase_price: String(product.purchase_price ?? ""),
    selling_price: String(product.selling_price ?? ""),
    stock: String(product.stock ?? 0),
    min_stock_alert: String(product.min_stock_alert ?? 5),
    description: product.description || "",
    image_url: product.image_url || "",
    is_active: product.is_active !== false,
    compatibility: (product.compatibility || []).map((c) => ({
      vehicle_company: c.vehicle_company || "",
      vehicle_model: c.vehicle_model || "",
      year_from: c.year_from ? String(c.year_from) : "",
      year_to: c.year_to ? String(c.year_to) : "",
      notes: c.notes || "",
    })),
  };
}

export default function ProductFormModal({ open, onClose, product, categories, onSaved, onCategoriesChanged }) {
  const isEdit = Boolean(product?.id);
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [saving, setSaving] = useState(false);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [categoryMode, setCategoryMode] = useState(false);

  useEffect(() => {
    if (!open) return;
    setForm(toForm(product, categories));
    setErrors({});
    setServerError("");
    setNewCategoryName("");
    setCategoryMode(false);
  }, [open, product, categories]);

  const set = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const setCompat = (index, key, value) => {
    setForm((prev) => ({
      ...prev,
      compatibility: prev.compatibility.map((row, i) => (i === index ? { ...row, [key]: value } : row)),
    }));
  };

  const addCompat = () => setForm((prev) => ({ ...prev, compatibility: [...prev.compatibility, { ...EMPTY_COMPAT }] }));
  const removeCompat = (index) =>
    setForm((prev) => ({ ...prev, compatibility: prev.compatibility.filter((_, i) => i !== index) }));

  const validate = () => {
    const next = {};
    if (form.name.trim().length < 2) next.name = "Name must be at least 2 characters.";
    if (form.part_number.trim().length < 2) next.part_number = "Part number is required (min 2 characters).";
    if (form.category_id === "__new__") {
      if (newCategoryName.trim().length < 2) next.category = "Enter a name for the new category.";
    } else if (!form.category_id) {
      next.category = "Select a category.";
    }
    const selling = Number(form.selling_price);
    if (form.selling_price === "" || Number.isNaN(selling) || selling <= 0) next.selling_price = "Selling price must be greater than 0.";
    const purchase = Number(form.purchase_price || 0);
    if (Number.isNaN(purchase) || purchase < 0) next.purchase_price = "Purchase price cannot be negative.";
    if (purchase > selling && selling > 0) next.purchase_price = "Purchase price is usually lower than selling price.";
    if (!isEdit) {
      const stock = Number(form.stock);
      if (form.stock === "" || !Number.isInteger(stock) || stock < 0) next.stock = "Stock must be a whole number ≥ 0.";
    }
    const alert = Number(form.min_stock_alert);
    if (form.min_stock_alert === "" || !Number.isInteger(alert) || alert < 0) next.min_stock_alert = "Min stock alert must be a whole number ≥ 0.";

    const badCompat = form.compatibility.findIndex((row) => !row.vehicle_company.trim() || !row.vehicle_model.trim());
    if (badCompat >= 0) next.compatibility = `Row ${badCompat + 1}: vehicle company and model are both required (or remove the row).`;
    const badYear = form.compatibility.findIndex(
      (row) => row.year_from && row.year_to && Number(row.year_from) > Number(row.year_to)
    );
    if (badYear >= 0) next.compatibility = `Row ${badYear + 1}: year from cannot be greater than year to.`;

    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const submit = async (event) => {
    event.preventDefault();
    setServerError("");
    if (!validate()) return;
    setSaving(true);
    try {
      let categoryId = form.category_id;
      if (categoryId === "__new__") {
        const { data } = await api.post("/admin/categories", { name: newCategoryName.trim() });
        categoryId = data.id;
        onCategoriesChanged?.();
      }

      const payload = {
        name: form.name.trim(),
        part_number: form.part_number.trim(),
        brand: form.brand.trim(),
        category_id: Number(categoryId),
        purchase_price: Number(form.purchase_price || 0),
        selling_price: Number(form.selling_price),
        min_stock_alert: Number(form.min_stock_alert),
        description: form.description.trim(),
        image_url: form.image_url.trim(),
        is_active: form.is_active,
        compatibility: form.compatibility.map((row) => ({
          vehicle_company: row.vehicle_company.trim(),
          vehicle_model: row.vehicle_model.trim(),
          year_from: row.year_from ? Number(row.year_from) : null,
          year_to: row.year_to ? Number(row.year_to) : null,
          notes: row.notes.trim(),
        })),
      };
      if (!isEdit) payload.stock = Number(form.stock);

      const response = isEdit
        ? await api.put(`/admin/products/${product.id}`, payload)
        : await api.post("/admin/products", payload);
      onSaved?.(response.data, isEdit);
      onClose?.();
    } catch (err) {
      setServerError(apiError(err, "Could not save the product."));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={saving ? undefined : onClose}
      title={isEdit ? "Edit product" : "Add new product"}
      subtitle={
        isEdit
          ? `${product.part_number} · Use the Inventory page to change stock (the ledger stays intact).`
          : "Product details, pricing, opening stock and vehicle compatibility."
      }
      maxWidth="max-w-3xl"
    >
      <form onSubmit={submit} className="space-y-5" noValidate>
        {serverError && (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {serverError}
          </div>
        )}

        {/* Basics */}
        <section>
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-400">Basic details</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="label" htmlFor="pf-name">Product name *</label>
              <input
                id="pf-name"
                value={form.name}
                onChange={(event) => set("name", event.target.value)}
                placeholder="e.g. Hero Splendor Plus Brake Shoe (Rear)"
                className={`input ${errors.name ? "border-rose-400" : ""}`}
                maxLength={200}
              />
              {errors.name && <p className="mt-1 text-xs text-rose-600">{errors.name}</p>}
            </div>
            <div>
              <label className="label" htmlFor="pf-part">Part number *</label>
              <input
                id="pf-part"
                value={form.part_number}
                onChange={(event) => set("part_number", event.target.value.toUpperCase())}
                placeholder="AP-BSH-9001"
                className={`input font-mono ${errors.part_number ? "border-rose-400" : ""}`}
                maxLength={60}
              />
              {errors.part_number && <p className="mt-1 text-xs text-rose-600">{errors.part_number}</p>}
            </div>
            <div>
              <label className="label" htmlFor="pf-brand">Brand</label>
              <input
                id="pf-brand"
                value={form.brand}
                onChange={(event) => set("brand", event.target.value)}
                placeholder="e.g. Hero"
                className="input"
                maxLength={100}
              />
            </div>
            <div>
              <label className="label" htmlFor="pf-category">Category *</label>
              <select
                id="pf-category"
                value={form.category_id}
                onChange={(event) => {
                  set("category_id", event.target.value);
                  setCategoryMode(event.target.value === "__new__");
                }}
                className={`input ${errors.category ? "border-rose-400" : ""}`}
              >
                <option value="">Select category…</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
                <option value="__new__">+ Create new category…</option>
              </select>
              {categoryMode && (
                <input
                  value={newCategoryName}
                  onChange={(event) => {
                    setNewCategoryName(event.target.value);
                    setErrors((prev) => ({ ...prev, category: undefined }));
                  }}
                  placeholder="New category name, e.g. Mirror Cap"
                  className="input mt-2"
                  maxLength={100}
                />
              )}
              {errors.category && <p className="mt-1 text-xs text-rose-600">{errors.category}</p>}
            </div>
            <div>
              <label className="label" htmlFor="pf-image">Image URL (optional)</label>
              <input
                id="pf-image"
                value={form.image_url}
                onChange={(event) => set("image_url", event.target.value)}
                placeholder="Leave blank to use category image"
                className="input"
                maxLength={500}
              />
            </div>
            <div className="sm:col-span-2">
              <label className="label" htmlFor="pf-desc">Description</label>
              <textarea
                id="pf-desc"
                value={form.description}
                onChange={(event) => set("description", event.target.value)}
                rows={2}
                placeholder="Short description shown in product details / chatbot card"
                className="input resize-y"
                maxLength={4000}
              />
            </div>
          </div>
        </section>

        {/* Pricing & stock */}
        <section>
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-400">Pricing & stock</h3>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="label" htmlFor="pf-purchase">Purchase price (₹)</label>
              <input
                id="pf-purchase"
                type="number"
                min="0"
                step="0.01"
                value={form.purchase_price}
                onChange={(event) => set("purchase_price", event.target.value)}
                className={`input ${errors.purchase_price ? "border-rose-400" : ""}`}
              />
              {errors.purchase_price && <p className="mt-1 text-xs text-rose-600">{errors.purchase_price}</p>}
            </div>
            <div>
              <label className="label" htmlFor="pf-selling">Selling price (₹) *</label>
              <input
                id="pf-selling"
                type="number"
                min="0.01"
                step="0.01"
                value={form.selling_price}
                onChange={(event) => set("selling_price", event.target.value)}
                className={`input ${errors.selling_price ? "border-rose-400" : ""}`}
              />
              {errors.selling_price && <p className="mt-1 text-xs text-rose-600">{errors.selling_price}</p>}
            </div>
            {!isEdit ? (
              <div>
                <label className="label" htmlFor="pf-stock">Opening stock</label>
                <input
                  id="pf-stock"
                  type="number"
                  min="0"
                  step="1"
                  value={form.stock}
                  onChange={(event) => set("stock", event.target.value)}
                  className={`input ${errors.stock ? "border-rose-400" : ""}`}
                />
                {errors.stock && <p className="mt-1 text-xs text-rose-600">{errors.stock}</p>}
              </div>
            ) : (
              <div>
                <label className="label">Current stock</label>
                <div className="input flex items-center bg-slate-100 font-semibold text-slate-600">{product.stock} units</div>
              </div>
            )}
            <div>
              <label className="label" htmlFor="pf-alert">Min stock alert</label>
              <input
                id="pf-alert"
                type="number"
                min="0"
                step="1"
                value={form.min_stock_alert}
                onChange={(event) => set("min_stock_alert", event.target.value)}
                className={`input ${errors.min_stock_alert ? "border-rose-400" : ""}`}
              />
              {errors.min_stock_alert && <p className="mt-1 text-xs text-rose-600">{errors.min_stock_alert}</p>}
            </div>
          </div>
          <label className="mt-4 inline-flex cursor-pointer items-center gap-2.5 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(event) => set("is_active", event.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-amber-500 focus:ring-amber-500"
            />
            Active (visible in the public store &amp; chatbot)
          </label>
        </section>

        {/* Compatibility */}
        <section>
          <div className="mb-3 flex items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">Vehicle compatibility</h3>
              <p className="mt-0.5 text-xs text-slate-500">The chatbot marks the part as a “verified fit” only for these vehicles.</p>
            </div>
            <button type="button" onClick={addCompat} className="btn btn-outline btn-sm">
              <Plus size={14} /> Add vehicle
            </button>
          </div>

          {form.compatibility.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-4 text-center text-xs text-slate-500">
              No vehicles added yet. The product stays public but won't be considered “verified” for any vehicle.
            </div>
          ) : (
            <div className="space-y-2.5">
              {form.compatibility.map((row, index) => (
                <div key={index} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <div className="grid gap-2 sm:grid-cols-[1fr_1fr_90px_90px_auto]">
                    <input
                      value={row.vehicle_company}
                      onChange={(event) => setCompat(index, "vehicle_company", event.target.value)}
                      placeholder="Company (Hero)"
                      aria-label={`Vehicle company row ${index + 1}`}
                      className="input"
                      maxLength={80}
                      list="vehicle-company-suggestions"
                    />
                    <input
                      value={row.vehicle_model}
                      onChange={(event) => setCompat(index, "vehicle_model", event.target.value)}
                      placeholder="Model (Splendor Plus)"
                      aria-label={`Vehicle model row ${index + 1}`}
                      className="input"
                      maxLength={120}
                    />
                    <input
                      value={row.year_from}
                      onChange={(event) => setCompat(index, "year_from", event.target.value.replace(/\D/g, ""))}
                      placeholder="From"
                      inputMode="numeric"
                      aria-label={`Year from row ${index + 1}`}
                      className="input"
                      maxLength={4}
                    />
                    <input
                      value={row.year_to}
                      onChange={(event) => setCompat(index, "year_to", event.target.value.replace(/\D/g, ""))}
                      placeholder="To"
                      inputMode="numeric"
                      aria-label={`Year to row ${index + 1}`}
                      className="input"
                      maxLength={4}
                    />
                    <button
                      type="button"
                      onClick={() => removeCompat(index)}
                      aria-label={`Remove vehicle row ${index + 1}`}
                      className="flex h-[38px] w-[38px] items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-400 transition hover:border-rose-300 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
          <datalist id="vehicle-company-suggestions">
            {["Hero", "Honda", "Bajaj", "TVS", "Royal Enfield", "Yamaha", "Suzuki", "Maruti Suzuki"].map((company) => (
              <option key={company} value={company} />
            ))}
          </datalist>
          {errors.compatibility && <p className="mt-2 text-xs text-rose-600">{errors.compatibility}</p>}
        </section>

        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" onClick={onClose} disabled={saving} className="btn btn-outline">
            <X size={15} /> Cancel
          </button>
          <button type="submit" disabled={saving} className="btn-dark">
            {saving ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />}
            {isEdit ? "Save changes" : "Create product"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
