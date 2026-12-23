import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Eye, EyeOff, Lock, LogIn, Mail, ShieldCheck, Wrench } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { apiError } from "../../lib/api";

export default function AdminLogin() {
  const { isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from || "/admin";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (isAuthenticated) return <Navigate to={from} replace />;

  const submit = async (event) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError("Please enter both email and password.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      await login(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(apiError(err, "Login failed. Please check your credentials."));
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = () => {
    setEmail("admin@autopartshub.local");
    setPassword("Admin@123");
    setError("");
  };

  return (
    <div className="grid min-h-screen bg-slate-950 lg:grid-cols-[1.05fr_0.95fr]">
      {/* Brand panel */}
      <div className="relative hidden overflow-hidden p-10 lg:flex lg:flex-col lg:justify-between">
        <div
          className="pointer-events-none absolute inset-0 opacity-50"
          style={{
            backgroundImage:
              "radial-gradient(650px circle at 20% 15%, rgba(245,158,11,0.35), transparent 60%), radial-gradient(500px circle at 80% 85%, rgba(56,189,248,0.18), transparent 60%)",
          }}
        />
        <Link to="/" className="relative flex items-center gap-2.5">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-400 text-slate-950">
            <Wrench size={20} />
          </span>
          <span className="text-lg font-extrabold tracking-tight text-white">AutoParts Hub</span>
        </Link>

        <div className="relative max-w-lg">
          <span className="inline-flex items-center gap-2 rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-xs font-semibold text-amber-300">
            <ShieldCheck size={13} /> Secure admin area
          </span>
          <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight text-white">
            Manage your catalogue, stock and orders — all in one place.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-300">
            Update products and prices, review the inventory ledger, confirm customer orders and respond to unresolved
            enquiries. The customer-facing chatbot replies instantly with the latest data.
          </p>
          <ul className="mt-6 space-y-2.5 text-sm text-slate-300">
            {[
              "Live price & stock updates — reflected instantly in the chatbot",
              "Transactional stock reservation when an order is confirmed",
              "Bulk CSV / Excel upload and export",
              "Sales, top products and low-stock reports",
            ].map((item) => (
              <li key={item} className="flex items-start gap-2">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" />
                {item}
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-xs text-slate-500">© {new Date().getFullYear()} AutoParts Hub · Demo admin panel</p>
      </div>

      {/* Login form panel */}
      <div className="flex items-center justify-center bg-slate-50 px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-500 hover:text-slate-800">
            <ArrowLeft size={15} /> Back to store
          </Link>

          <div className="card mt-5 p-6 sm:p-8">
            <div className="flex items-center gap-3 lg:hidden">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-amber-400">
                <Wrench size={20} />
              </span>
              <span className="text-lg font-extrabold tracking-tight text-slate-900">AutoParts Hub</span>
            </div>

            <h2 className="mt-5 text-2xl font-extrabold tracking-tight text-slate-900 lg:mt-0">Admin login</h2>
            <p className="mt-1 text-sm text-slate-500">Sign in to manage products, inventory and orders.</p>

            {error && (
              <div role="alert" className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
                {error}
              </div>
            )}

            <form onSubmit={submit} className="mt-5 space-y-4" noValidate>
              <div>
                <label className="label" htmlFor="admin-email">Email</label>
                <div className="relative">
                  <Mail size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    id="admin-email"
                    type="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    placeholder="admin@autopartshub.local"
                    autoComplete="username"
                    className="input pl-9"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="label" htmlFor="admin-password">Password</label>
                <div className="relative">
                  <Lock size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    id="admin-password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder="••••••••"
                    autoComplete="current-password"
                    className="input pl-9 pr-10"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <button type="submit" disabled={submitting} className="btn-dark w-full py-2.5">
                {submitting ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Signing in…
                  </>
                ) : (
                  <>
                    <LogIn size={16} /> Sign in to dashboard
                  </>
                )}
              </button>
            </form>

            <div className="mt-6 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-3.5 text-xs text-slate-600">
              <div className="flex items-center justify-between gap-2">
                <p className="font-bold text-slate-800">Demo credentials</p>
                <button type="button" onClick={fillDemo} className="font-semibold text-amber-700 hover:underline">
                  Auto-fill
                </button>
              </div>
              <p className="mt-1.5 font-mono text-[11px] text-slate-600">admin@autopartshub.local</p>
              <p className="font-mono text-[11px] text-slate-600">Admin@123</p>
              <p className="mt-1.5 text-[11px] text-slate-500">
                (Default from <span className="font-mono">backend/.env</span> — change in production.)
              </p>
            </div>
          </div>

          <p className="mt-4 text-center text-xs text-slate-500">
            Are you a customer? <Link to="/" className="font-semibold text-amber-700 hover:underline">Back to the store</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
