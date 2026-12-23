import { MessageCircle } from "lucide-react";
import { formatINR } from "../lib/format";
import { useChat } from "../context/ChatContext";

export default function ProductCard({ product, onCategoryClick }) {
  const { openWithProduct } = useChat();
  const outOfStock = product.stock <= 0;

  return (
    <article className="card group flex flex-col overflow-hidden transition hover:-translate-y-0.5 hover:shadow-md">
      <div className="relative aspect-[4/3] overflow-hidden bg-slate-900">
        <img
          src={product.image_url || "/static/products/generic.svg"}
          alt={product.name}
          loading="lazy"
          className={`h-full w-full object-cover transition duration-300 group-hover:scale-[1.03] ${
            outOfStock ? "opacity-60 grayscale" : ""
          }`}
          onError={(event) => {
            event.currentTarget.src = "/static/products/generic.svg";
          }}
        />
        <button
          type="button"
          onClick={() => onCategoryClick?.(product.category_id)}
          className="absolute left-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-bold text-slate-800 shadow-sm backdrop-blur transition hover:bg-white"
          title={`Show all ${product.category_name}`}
        >
          {product.category_name}
        </button>
        <span
          className={`absolute right-2.5 top-2.5 rounded-full px-2.5 py-1 text-[11px] font-bold shadow-sm ${
            outOfStock ? "bg-rose-600 text-white" : "bg-emerald-500 text-white"
          }`}
        >
          {outOfStock ? "Out of stock" : `${product.stock} in stock`}
        </span>
      </div>

      <div className="flex flex-1 flex-col p-4">
        <h3 className="line-clamp-2 text-sm font-bold leading-snug text-slate-900" title={product.name}>
          {product.name}
        </h3>
        <p className="mt-1 text-xs text-slate-500">
          {product.brand ? `${product.brand} · ` : ""}
          <span className="font-mono">{product.part_number}</span>
        </p>

        <p className="mt-2 line-clamp-2 text-xs text-slate-500" title={product.compatibility_summary}>
          <span className="font-semibold text-slate-600">Fits:</span> {product.compatibility_summary}
        </p>

        <div className="mt-auto flex items-end justify-between gap-2 pt-4">
          <div>
            <p className="text-[11px] uppercase tracking-wide text-slate-400">Price</p>
            <p className="text-lg font-extrabold text-slate-900">{formatINR(product.selling_price)}</p>
          </div>
          <button
            type="button"
            onClick={() => openWithProduct(product)}
            className={`btn btn-sm ${outOfStock ? "btn-outline" : "btn-dark"}`}
            title="Ask the chatbot about this part"
          >
            <MessageCircle size={14} />
            {outOfStock ? "Ask bot" : "Order via chat"}
          </button>
        </div>
      </div>
    </article>
  );
}
