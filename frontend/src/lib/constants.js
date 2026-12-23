// Shared UI constants for the admin area.

export const ORDER_STATUSES = [
  "new",
  "confirmed",
  "processing",
  "packed",
  "dispatched",
  "delivered",
  "cancelled",
];

export const STATUS_LABELS = {
  new: "New",
  confirmed: "Confirmed",
  processing: "Processing",
  packed: "Packed",
  dispatched: "Dispatched",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

export const STATUS_STYLES = {
  new: "bg-sky-100 text-sky-800",
  confirmed: "bg-indigo-100 text-indigo-800",
  processing: "bg-amber-100 text-amber-800",
  packed: "bg-violet-100 text-violet-800",
  dispatched: "bg-cyan-100 text-cyan-800",
  delivered: "bg-emerald-100 text-emerald-800",
  cancelled: "bg-rose-100 text-rose-700",
};

export const MOVEMENT_LABELS = {
  in: "Stock In",
  out: "Stock Out",
  adjustment: "Adjustment",
  order: "Order Confirmed",
  order_cancel: "Order Cancelled",
};

export const MOVEMENT_STYLES = {
  in: "bg-emerald-100 text-emerald-800",
  out: "bg-rose-100 text-rose-700",
  adjustment: "bg-amber-100 text-amber-800",
  order: "bg-indigo-100 text-indigo-800",
  order_cancel: "bg-slate-200 text-slate-700",
};

export const PRODUCT_STATUSES = [
  { value: "all", label: "All products" },
  { value: "active", label: "Active" },
  { value: "inactive", label: "Inactive" },
  { value: "low_stock", label: "Low stock" },
  { value: "out_of_stock", label: "Out of stock" },
];
