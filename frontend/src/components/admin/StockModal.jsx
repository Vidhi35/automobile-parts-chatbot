import { useEffect, useState } from "react";
import { Boxes, Loader2, Minus, Plus } from "lucide-react";
import { Modal } from "../ui";
import { api, apiError } from "../../lib/api";

/**
 * Stock editor used from both the Products and Inventory pages.
 * - "set":   absolute stock value (PATCH /admin/products/{id}/stock)
 * - "in":    add units           (POST  /admin/products/{id}/stock/adjust)
 * - "out":   remove units        (POST  /admin/products/{id}/stock/adjust)
 */
export default function StockModal({ open, onClose, product, defaultMode = "in", onSaved }) {
  const [mode, setMode] = useState(defaultMode);
  const [value, setValue] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || !product) return;
    setMode(defaultMode);
    setValue(defaultMode === "set" ? String(product.stock) : "");
    setReason("");
    setError("");
  }, [open, product, defaultMode]);

  if (!product) return null;

  const numeric = Number(value);
  const valid = value !== "" && Number.isInteger(numeric);
  let preview = product.stock;
  if (valid) {
    if (mode === "set") preview = numeric;
    else if (mode === "in") preview = product.stock + numeric;
    else preview = product.stock - numeric;
  }
  const previewInvalid = preview < 0;
  const noChange = valid && mode !== "set" && numeric === 0;

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (!valid) {
      setError("Please enter a whole number (e.g. 5).");
      return;
    }
    if (numeric < 0) {
      setError("Value cannot be negative.");
      return;
    }
    if (mode === "set" && numeric === product.stock) {
      setError("Stock is already at this value.");
      return;
    }
    if (mode !== "set" && numeric === 0) {
      setError("Change cannot be 0.");
      return;
    }
    if (previewInvalid) {
      setError(`Stock cannot be negative. Only ${product.stock} is available.`);
      return;
    }

    setSaving(true);
    try {
      let response;
      if (mode === "set") {
        response = await api.patch(`/admin/products/${product.id}/stock`, {
          stock: numeric,
          reason: reason.trim() || "Manual stock update",
        });
      } else {
        response = await api.post(`/admin/products/${product.id}/stock/adjust`, {
          change: mode === "in" ? numeric : -numeric,
          reason: reason.trim() || (mode === "in" ? "Stock received" : "Manual stock out"),
        });
      }
      onSaved?.(response.data);
      onClose?.();
    } catch (err) {
      setError(apiError(err, "Could not update the stock."));
    } finally {
      setSaving(false);
    }
  };

  const modes = [
    { key: "in", label: "Stock In (+)", icon: Plus },
    { key: "out", label: "Stock Out (−)", icon: Minus },
    { key: "set", label: "Set exact", icon: Boxes },
  ];

  return (
    <Modal
      open={open}
      onClose={saving ? undefined : onClose}
      title="Update stock"
      subtitle={`${product.name} · ${product.part_number}`}
      maxWidth="max-w-md"
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div className="grid grid-cols-3 gap-2">
          {modes.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => {
                setMode(item.key);
                setValue(item.key === "set" ? String(product.stock) : "");
                setError("");
              }}
              className={`flex flex-col items-center gap-1 rounded-xl border px-2 py-2.5 text-xs font-bold transition ${
                mode === item.key
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <item.icon size={16} />
              {item.label}
            </button>
          ))}
        </div>

        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm">
          <span className="text-slate-500">Current stock</span>
          <span className="font-bold text-slate-900">{product.stock} units</span>
        </div>

        <div>
          <label className="label" htmlFor="stock-value">
            {mode === "set" ? "New stock value *" : mode === "in" ? "Units to add *" : "Units to remove *"}
          </label>
          <input
            id="stock-value"
            type="number"
            min="0"
            step="1"
            value={value}
            onChange={(event) => {
              setValue(event.target.value);
              setError("");
            }}
            placeholder={mode === "set" ? "e.g. 25" : "e.g. 10"}
            className="input"
            autoFocus
          />
        </div>

        <div>
          <label className="label" htmlFor="stock-reason">Reason (recorded in the ledger)</label>
          <input
            id="stock-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder={mode === "in" ? "e.g. New purchase / supplier GRN" : mode === "out" ? "e.g. Damaged / returned" : "e.g. Physical stock count"}
            className="input"
            maxLength={255}
          />
        </div>

        <div
          className={`flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm ${
            previewInvalid ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-800"
          }`}
        >
          <span>Stock after saving</span>
          <span className="font-extrabold">
            {valid ? `${preview} units` : `${product.stock} units`}
            {previewInvalid && " — invalid"}
          </span>
        </div>

        {error && (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" onClick={onClose} disabled={saving} className="btn btn-outline">
            Cancel
          </button>
          <button type="submit" disabled={saving || previewInvalid || noChange} className="btn-dark">
            {saving ? <Loader2 size={15} className="animate-spin" /> : <Boxes size={15} />} Update stock
          </button>
        </div>
      </form>
    </Modal>
  );
}
