import { useEffect, useState } from "react";
import { IndianRupee, Loader2, Save } from "lucide-react";
import { Modal } from "../ui";
import { api, apiError } from "../../lib/api";
import { formatINR } from "../../lib/format";

export default function PriceModal({ open, onClose, product, onSaved }) {
  const [sellingPrice, setSellingPrice] = useState("");
  const [purchasePrice, setPurchasePrice] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open || !product) return;
    setSellingPrice(String(product.selling_price ?? ""));
    setPurchasePrice(String(product.purchase_price ?? ""));
    setError("");
  }, [open, product]);

  if (!product) return null;

  const selling = Number(sellingPrice);
  const purchase = Number(purchasePrice || 0);
  const margin = selling > 0 ? selling - purchase : 0;
  const marginPercent = selling > 0 ? (margin / selling) * 100 : 0;

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (sellingPrice === "" || Number.isNaN(selling) || selling <= 0) {
      setError("Selling price must be greater than 0.");
      return;
    }
    if (Number.isNaN(purchase) || purchase < 0) {
      setError("Purchase price cannot be negative.");
      return;
    }
    setSaving(true);
    try {
      const { data } = await api.patch(`/admin/products/${product.id}/price`, {
        selling_price: selling,
        purchase_price: purchase,
      });
      onSaved?.(data);
      onClose?.();
    } catch (err) {
      setError(apiError(err, "Could not update the price."));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={saving ? undefined : onClose}
      title="Update price"
      subtitle={`${product.name} · ${product.part_number}`}
      maxWidth="max-w-md"
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div className="rounded-xl bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
          As soon as you save, the new price appears instantly in the customer chatbot and store. Existing orders keep
          their snapshotted price.
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="price-selling">Selling price (₹) *</label>
            <input
              id="price-selling"
              type="number"
              min="0.01"
              step="0.01"
              value={sellingPrice}
              onChange={(event) => setSellingPrice(event.target.value)}
              className="input"
              autoFocus
            />
          </div>
          <div>
            <label className="label" htmlFor="price-purchase">Purchase price (₹)</label>
            <input
              id="price-purchase"
              type="number"
              min="0"
              step="0.01"
              value={purchasePrice}
              onChange={(event) => setPurchasePrice(event.target.value)}
              className="input"
            />
          </div>
        </div>

        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm">
          <span className="text-slate-500">Current selling price</span>
          <span className="font-bold text-slate-900">{formatINR(product.selling_price)}</span>
        </div>
        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm">
          <span className="text-slate-500">New margin (per unit)</span>
          <span className={`font-bold ${margin < 0 ? "text-rose-600" : "text-emerald-700"}`}>
            {formatINR(margin)} {selling > 0 && `(${marginPercent.toFixed(1)}%)`}
          </span>
        </div>
        {margin < 0 && <p className="text-xs text-rose-600">Warning: selling price is lower than purchase price (loss per unit).</p>}

        {error && (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" onClick={onClose} disabled={saving} className="btn btn-outline">
            Cancel
          </button>
          <button type="submit" disabled={saving} className="btn-dark">
            {saving ? <Loader2 size={15} className="animate-spin" /> : <IndianRupee size={15} />} Save price
          </button>
        </div>
      </form>
    </Modal>
  );
}
