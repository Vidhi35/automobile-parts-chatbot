export function formatINR(value) {
  const number = Number(value || 0);
  return "₹" + number.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
}

export function formatDate(value, withTime = true) {
  if (!value) return "—";
  // Backend timestamps are UTC; SQLite may return them without a timezone suffix.
  const raw = typeof value === "string" && !/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? `${value}Z` : value;
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return "—";
  const options = { day: "2-digit", month: "short", year: "numeric" };
  if (withTime) Object.assign(options, { hour: "2-digit", minute: "2-digit" });
  return date.toLocaleString("en-IN", options);
}

export function formatDay(value) {
  if (!value) return "—";
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

export function initials(name = "") {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

export function stockLabel(product) {
  if (!product) return "";
  if (product.stock <= 0) return "Out of stock";
  if (product.stock <= (product.min_stock_alert ?? 5)) return `Only ${product.stock} left`;
  return `${product.stock} in stock`;
}
