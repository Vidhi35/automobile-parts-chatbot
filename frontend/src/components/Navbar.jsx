import { Link, NavLink } from "react-router-dom";
import { MessageCircle, Search, ShieldCheck, Wrench } from "lucide-react";
import { useChat } from "../context/ChatContext";

const navLinkClass = ({ isActive }) =>
  `rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"
  }`;

export default function Navbar() {
  const { openChat, config } = useChat();
  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-slate-950/95 backdrop-blur">
      <div className="container-page flex h-16 items-center justify-between gap-3">
        <Link to="/" className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-400 text-slate-950">
            <Wrench size={19} />
          </span>
          <span className="leading-tight">
            <span className="block text-base font-extrabold tracking-tight text-white">
              {config?.business_name || "AutoParts Hub"}
            </span>
            <span className="hidden text-[11px] text-slate-400 sm:block">
              {config?.tagline || "Genuine spare parts for every ride"}
            </span>
          </span>
        </Link>

        <nav className="flex items-center gap-1">
          <NavLink to="/" end className={navLinkClass}>
            Home
          </NavLink>
          <NavLink to="/track" className={navLinkClass}>
            <span className="hidden items-center gap-1.5 sm:inline-flex">
              <Search size={15} /> Track Order
            </span>
            <span className="sm:hidden">Track</span>
          </NavLink>
          <NavLink to="/admin" className={navLinkClass}>
            <span className="hidden items-center gap-1.5 sm:inline-flex">
              <ShieldCheck size={15} /> Admin
            </span>
            <span className="sm:hidden">Admin</span>
          </NavLink>
          <button type="button" onClick={openChat} className="btn-primary btn-sm ml-2 hidden md:inline-flex">
            <MessageCircle size={15} /> Chat with us
          </button>
        </nav>
      </div>
    </header>
  );
}
