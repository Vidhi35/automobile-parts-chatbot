import { Link } from "react-router-dom";
import { MapPin, Phone, Wrench } from "lucide-react";
import { useChat } from "../context/ChatContext";

export default function Footer() {
  const { config } = useChat();
  return (
    <footer className="mt-16 bg-slate-950 text-slate-300">
      <div className="container-page grid gap-8 py-10 md:grid-cols-3">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-400 text-slate-950">
              <Wrench size={19} />
            </span>
            <span className="text-lg font-extrabold text-white">{config?.business_name || "AutoParts Hub"}</span>
          </div>
          <p className="mt-3 max-w-sm text-sm leading-relaxed text-slate-400">
            {config?.tagline || "Genuine spare parts for every ride"}. Genuine spare parts for bikes and cars — at the
            right price, with live stock and verified compatibility.
          </p>
        </div>
        <div>
          <h3 className="text-sm font-bold uppercase tracking-wide text-white">Quick Links</h3>
          <ul className="mt-3 space-y-2 text-sm">
            <li>
              <Link to="/" className="hover:text-amber-400">
                Browse Products
              </Link>
            </li>
            <li>
              <Link to="/track" className="hover:text-amber-400">
                Track Your Order
              </Link>
            </li>
            <li>
              <Link to="/admin" className="hover:text-amber-400">
                Admin Dashboard
              </Link>
            </li>
            <li>
              <Link to="/docs" className="hover:text-amber-400">
                API Documentation
              </Link>
            </li>
          </ul>
        </div>
        <div>
          <h3 className="text-sm font-bold uppercase tracking-wide text-white">Visit Our Store</h3>
          <ul className="mt-3 space-y-2.5 text-sm text-slate-400">
            <li className="flex gap-2">
              <MapPin size={16} className="mt-0.5 shrink-0 text-amber-400" />
              {config?.business_address || "Shop 14, MG Road, Pune, Maharashtra 411001"}
            </li>
            <li className="flex gap-2">
              <Phone size={16} className="mt-0.5 shrink-0 text-amber-400" />
              {config?.business_phone || "+91 98765 43210"}
            </li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10 py-4">
        <p className="container-page text-center text-xs text-slate-500">
          © {new Date().getFullYear()} {config?.business_name || "AutoParts Hub"} · Demo project · Prices and stock are
          served live from the database.
        </p>
      </div>
    </footer>
  );
}
