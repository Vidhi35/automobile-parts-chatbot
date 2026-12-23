import { useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Download, FileSpreadsheet, Loader2, Upload } from "lucide-react";
import { Modal } from "../ui";
import { api, apiError } from "../../lib/api";
import { downloadFile } from "../../lib/download";

export default function BulkUploadModal({ open, onClose, onUploaded }) {
  const [file, setFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const inputRef = useRef(null);

  const reset = () => {
    setFile(null);
    setError("");
    setResult(null);
    setDragging(false);
  };

  const close = () => {
    if (uploading) return;
    reset();
    onClose?.();
  };

  const pickFile = (candidate) => {
    if (!candidate) return;
    const name = candidate.name.toLowerCase();
    if (!name.endsWith(".csv") && !name.endsWith(".xlsx") && !name.endsWith(".xlsm")) {
      setError("Please upload a .csv or .xlsx file only.");
      return;
    }
    if (candidate.size > 5 * 1024 * 1024) {
      setError("File is larger than 5 MB.");
      return;
    }
    setError("");
    setResult(null);
    setFile(candidate);
  };

  const downloadTemplate = async () => {
    setDownloading(true);
    setError("");
    try {
      await downloadFile("/admin/products/template", "products_upload_template.csv");
    } catch (err) {
      setError(apiError(err, "Could not download the template."));
    } finally {
      setDownloading(false);
    }
  };

  const upload = async () => {
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await api.post("/admin/products/bulk-upload", formData);
      setResult(data);
      onUploaded?.(data);
    } catch (err) {
      setError(apiError(err, "Upload failed."));
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={close}
      title="Bulk upload products"
      subtitle="Create or update products from CSV or Excel (.xlsx) — one row = one product + one vehicle compatibility."
      maxWidth="max-w-2xl"
    >
      <div className="space-y-4">
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs leading-relaxed text-slate-600">
          <p className="font-bold text-slate-800">Required columns</p>
          <p className="mt-1">
            <span className="font-mono">part_number, name, category, selling_price</span> — optional:{" "}
            <span className="font-mono">
              brand, purchase_price, stock, min_stock_alert, description, image_url, vehicle_company, vehicle_model,
              year_from, year_to, notes
            </span>
            .
          </p>
          <p className="mt-1.5">
            A row with an existing <span className="font-mono">part_number</span> updates that product (price, stock,
            adds compatibility). Add multiple rows for the same part to attach multiple vehicles. Any stock change is
            automatically recorded in the ledger.
          </p>
          <button
            type="button"
            onClick={downloadTemplate}
            disabled={downloading}
            className="btn btn-outline btn-sm mt-2.5"
          >
            {downloading ? <Loader2 size={14} className="animate-spin" /> : <Download size={14} />} Download CSV template
            (with samples)
          </button>
        </div>

        {!result && (
          <>
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                pickFile(event.dataTransfer.files?.[0]);
              }}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") inputRef.current?.click();
              }}
              className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-4 py-8 text-center transition ${
                dragging ? "border-amber-400 bg-amber-50" : "border-slate-300 bg-white hover:border-amber-300 hover:bg-slate-50"
              }`}
            >
              <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-900 text-amber-400">
                <FileSpreadsheet size={22} />
              </span>
              <p className="mt-3 text-sm font-bold text-slate-800">
                {file ? file.name : "Drop your .csv / .xlsx file here, or click to browse"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {file ? `${(file.size / 1024).toFixed(1)} KB · ready to upload` : "Max 5 MB · max 5000 rows per upload"}
              </p>
              <input
                ref={inputRef}
                type="file"
                accept=".csv,.xlsx,.xlsm"
                className="hidden"
                onChange={(event) => {
                  pickFile(event.target.files?.[0]);
                  event.target.value = "";
                }}
              />
            </div>

            {error && (
              <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
                {error}
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
              <button type="button" onClick={close} disabled={uploading} className="btn btn-outline">
                Cancel
              </button>
              <button type="button" onClick={upload} disabled={!file || uploading} className="btn-dark">
                {uploading ? <Loader2 size={15} className="animate-spin" /> : <Upload size={15} />}
                {uploading ? "Uploading…" : "Upload & import"}
              </button>
            </div>
          </>
        )}

        {result && (
          <>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {[
                { label: "Total rows", value: result.total_rows, tone: "bg-slate-100 text-slate-800" },
                { label: "Created", value: result.created, tone: "bg-emerald-100 text-emerald-800" },
                { label: "Updated", value: result.updated, tone: "bg-sky-100 text-sky-800" },
                { label: "Skipped", value: result.skipped, tone: "bg-rose-100 text-rose-800" },
              ].map((item) => (
                <div key={item.label} className={`rounded-xl px-3 py-2.5 ${item.tone}`}>
                  <p className="text-[11px] font-semibold uppercase tracking-wide opacity-70">{item.label}</p>
                  <p className="text-2xl font-extrabold">{item.value}</p>
                </div>
              ))}
            </div>

            <div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3.5 py-2.5 text-sm text-slate-700">
              <CheckCircle2 size={16} className="text-emerald-600" />
              {result.compatibilities_added} new vehicle compatibility row(s) added.
            </div>

            {result.errors?.length > 0 && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-3.5">
                <p className="flex items-center gap-2 text-sm font-bold text-amber-900">
                  <AlertTriangle size={16} /> {result.errors.length} row(s) skipped
                </p>
                <ul className="thin-scroll mt-2 max-h-44 space-y-1 overflow-y-auto text-xs text-amber-900">
                  {result.errors.map((message, index) => (
                    <li key={index} className="rounded-lg bg-white/70 px-2.5 py-1.5">
                      {message}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
              <button type="button" onClick={reset} className="btn btn-outline">
                Upload another file
              </button>
              <button type="button" onClick={close} className="btn-dark">
                Done
              </button>
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
