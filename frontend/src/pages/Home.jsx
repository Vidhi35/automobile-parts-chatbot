import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BadgeCheck,
  Bike,
  Car,
  CheckCircle2,
  Cog,
  Filter,
  Headphones,
  MessageCircle,
  PackageSearch,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Truck,
  Wrench,
  X,
} from "lucide-react";
import Navbar from "../components/Navbar";
import Footer from "../components/Footer";
import ProductCard from "../components/ProductCard";
import { EmptyState, ErrorBanner, Pagination, Spinner } from "../components/ui";
import { api, apiError } from "../lib/api";
import { useChat } from "../context/ChatContext";

const DEFAULT_FILTERS = {
  q: "",
  category_id: "",
  brand: "",
  vehicle_company: "",
  vehicle_model: "",
  in_stock: false,
  sort: "relevance",
};

const PAGE_SIZE = 12;

function CategoryIcon({ name, size = 18 }) {
  const lower = (name || "").toLowerCase();
  let Icon = Wrench;
  if (lower.includes("oil") || lower.includes("fluid") || lower.includes("coolant")) Icon = Sparkles;
  else if (lower.includes("brake")) Icon = Cog;
  else if (lower.includes("battery") || lower.includes("electrical") || lower.includes("light") || lower.includes("bulb"))
    Icon = ShieldCheck;
  else if (lower.includes("filter")) Icon = Filter;
  else if (lower.includes("tyre") || lower.includes("wheel")) Icon = Cog;
  else if (lower.includes("mirror") || lower.includes("body") || lower.includes("seat")) Icon = Car;
  else if (lower.includes("chain") || lower.includes("sprocket") || lower.includes("clutch") || lower.includes("gear"))
    Icon = Settings;
  return <Icon size={size} />;
}

export default function Home() {
  const { openChat, openWithMessage, config } = useChat();

  const [categories, setCategories] = useState([]);
  const [filterMeta, setFilterMeta] = useState(null);
  const [heroQuery, setHeroQuery] = useState("");
  const [showAllCategories, setShowAllCategories] = useState(false);

  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  // ---- load categories + filter metadata once ----
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [cats, meta] = await Promise.all([api.get("/categories"), api.get("/products/filters")]);
        if (cancelled) return;
        setCategories(cats.data || []);
        setFilterMeta(meta.data || null);
      } catch {
        // Non-fatal: the catalogue below still renders
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // ---- load products whenever filters/page change ----
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    const params = { page, page_size: PAGE_SIZE, sort: filters.sort };
    if (filters.q.trim()) params.q = filters.q.trim();
    if (filters.category_id) params.category_id = filters.category_id;
    if (filters.brand) params.brand = filters.brand;
    if (filters.vehicle_company) params.vehicle_company = filters.vehicle_company;
    if (filters.vehicle_model) params.vehicle_model = filters.vehicle_model;
    if (filters.in_stock) params.in_stock = true;

    api
      .get("/products", { params })
      .then((response) => {
        if (cancelled) return;
        setData(response.data);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(apiError(err, "Could not load products. Is the backend running?"));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [filters, page, reloadKey]);

  const patchFilters = (patch) => {
    setFilters((prev) => ({ ...prev, ...patch }));
    setPage(1);
  };

  const scrollToCatalogue = () => {
    document.getElementById("catalogue")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const submitHeroSearch = (event) => {
    event.preventDefault();
    patchFilters({ q: heroQuery.trim() });
    scrollToCatalogue();
  };

  const selectCategory = (categoryId) => {
    patchFilters({ category_id: categoryId ? String(categoryId) : "" });
    scrollToCatalogue();
  };

  const resetFilters = () => {
    setHeroQuery("");
    setFilters(DEFAULT_FILTERS);
    setPage(1);
  };

  const vehicleModels = useMemo(() => {
    if (!filterMeta || !filters.vehicle_company) return [];
    return filterMeta.vehicles.find((v) => v.company === filters.vehicle_company)?.models || [];
  }, [filterMeta, filters.vehicle_company]);

  const activeFilterCount = useMemo(
    () =>
      ["q", "category_id", "brand", "vehicle_company", "vehicle_model"].filter((key) => filters[key]).length +
      (filters.in_stock ? 1 : 0),
    [filters]
  );

  const visibleCategories = showAllCategories ? categories : categories.slice(0, 12);
  const selectedCategoryName = categories.find((c) => String(c.id) === String(filters.category_id))?.name;

  const suggestions = [
    "How much is a Splendor brake shoe?",
    "Honda Activa 6G engine oil",
    "Is a Pulsar 150 air filter available?",
    "Track my order",
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />

      {/* ============================== HERO ============================== */}
      <section className="relative overflow-hidden bg-slate-950 text-white">
        <div
          className="pointer-events-none absolute inset-0 opacity-40"
          style={{
            backgroundImage:
              "radial-gradient(600px circle at 15% 20%, rgba(245,158,11,0.35), transparent 60%), radial-gradient(500px circle at 85% 70%, rgba(56,189,248,0.18), transparent 60%)",
          }}
        />
        <div className="container-page relative grid gap-10 py-14 lg:grid-cols-[1.15fr_0.85fr] lg:items-center lg:py-20">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1 text-xs font-semibold text-amber-300">
              <Sparkles size={13} /> Smart spare-parts assistant · Ask in English or Hinglish
            </span>
            <h1 className="mt-5 text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl">
              The right spare part,
              <span className="text-amber-400"> at the right price</span>, in one chat.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-slate-300">
              Ask by part name, part number or vehicle model for your bike or car — our chatbot shares live price,
              stock and compatibility from the database and can place your order too.
            </p>

            {/* Hero search */}
            <form onSubmit={submitHeroSearch} className="mt-7 flex max-w-xl flex-col gap-2 sm:flex-row">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-slate-400" size={18} />
                <input
                  value={heroQuery}
                  onChange={(event) => setHeroQuery(event.target.value)}
                  placeholder="Search part name, part number… e.g. brake shoe, AP-CLP-1037"
                  aria-label="Search spare parts"
                  className="h-12 w-full rounded-xl border border-white/10 bg-white/10 pl-11 pr-4 text-sm text-white placeholder-slate-400 backdrop-blur transition focus:border-amber-400 focus:outline-none focus:ring-2 focus:ring-amber-400/30"
                />
              </div>
              <button type="submit" className="btn-primary h-12 px-5">
                <Search size={17} /> Search
              </button>
              <button type="button" onClick={openChat} className="btn h-12 border border-white/15 bg-white/5 px-5 text-white hover:bg-white/10">
                <MessageCircle size={17} /> Ask Chatbot
              </button>
            </form>

            <div className="mt-4 flex flex-wrap gap-2">
              {suggestions.map((text) => (
                <button
                  key={text}
                  type="button"
                  onClick={() => openWithMessage(text)}
                  className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-300 transition hover:border-amber-400/40 hover:text-amber-300"
                >
                  “{text}”
                </button>
              ))}
            </div>
          </div>

          {/* Hero side card */}
          <div className="relative hidden animate-fade-up lg:block">
            <div className="rounded-3xl border border-white/10 bg-white/5 p-5 backdrop-blur">
              <div className="flex items-center gap-3 border-b border-white/10 pb-4">
                <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-amber-400 text-slate-950">
                  <Wrench size={22} />
                </span>
                <div>
                  <p className="text-sm font-bold">{config?.business_name || "AutoParts Hub"} Assistant</p>
                  <p className="flex items-center gap-1.5 text-xs text-emerald-300">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> Online · Live prices & stock
                  </p>
                </div>
              </div>
              <div className="space-y-3 pt-4 text-sm">
                <div className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm bg-slate-800 px-3.5 py-2 text-slate-200">
                  How much is a Splendor clutch plate?
                </div>
                <div className="max-w-[92%] rounded-2xl rounded-tl-sm bg-white px-3.5 py-2.5 text-slate-800 shadow">
                  <p className="font-semibold">Hero Splendor Plus Clutch Plate Kit</p>
                  <p className="mt-0.5 text-xs text-slate-500">AP-CLP-1037 · Hero</p>
                  <p className="mt-1.5 text-base font-extrabold">₹590</p>
                  <p className="text-xs text-emerald-600">Stock: 22 available</p>
                </div>
              </div>
              <div className="mt-4 grid grid-cols-3 gap-2 border-t border-white/10 pt-4 text-center">
                <div>
                  <p className="text-lg font-extrabold text-amber-400">{data.total || 115}+</p>
                  <p className="text-[11px] text-slate-400">Parts in catalogue</p>
                </div>
                <div>
                  <p className="text-lg font-extrabold text-amber-400">{categories.length || 23}</p>
                  <p className="text-[11px] text-slate-400">Categories</p>
                </div>
                <div>
                  <p className="text-lg font-extrabold text-amber-400">8</p>
                  <p className="text-[11px] text-slate-400">Vehicle brands</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Trust strip */}
        <div className="relative border-t border-white/10 bg-slate-950/60">
          <div className="container-page grid gap-4 py-5 text-sm sm:grid-cols-2 lg:grid-cols-4">
            {[
              { icon: BadgeCheck, title: "Verified compatibility", text: "Fitment checked for your vehicle model" },
              { icon: ShieldCheck, title: "Live price & stock", text: "Every reply comes from the database, never a guess" },
              { icon: Truck, title: "Home delivery or pickup", text: "Order and track right inside the chat" },
              { icon: Headphones, title: "English & Hinglish support", text: "Ask in your own words, 24x7" },
            ].map((item) => (
              <div key={item.title} className="flex items-start gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-400/10 text-amber-400">
                  <item.icon size={18} />
                </span>
                <div>
                  <p className="font-semibold text-white">{item.title}</p>
                  <p className="text-xs text-slate-400">{item.text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ============================== CATEGORIES ============================== */}
      <section className="container-page pt-12">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-amber-600">Shop by category</p>
            <h2 className="mt-1 text-2xl font-extrabold tracking-tight text-slate-900">Parts for every ride</h2>
          </div>
          {categories.length > 12 && (
            <button type="button" onClick={() => setShowAllCategories((v) => !v)} className="btn btn-outline btn-sm">
              {showAllCategories ? "Show less" : `Show all ${categories.length} categories`}
            </button>
          )}
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {visibleCategories.map((category) => {
            const active = String(filters.category_id) === String(category.id);
            return (
              <button
                key={category.id}
                type="button"
                onClick={() => selectCategory(active ? "" : category.id)}
                className={`group flex flex-col items-start gap-2 rounded-2xl border p-3.5 text-left transition ${
                  active
                    ? "border-amber-400 bg-amber-50 shadow-sm ring-2 ring-amber-400/30"
                    : "border-slate-200 bg-white hover:-translate-y-0.5 hover:border-amber-300 hover:shadow-sm"
                }`}
              >
                <span
                  className={`flex h-9 w-9 items-center justify-center rounded-xl transition ${
                    active ? "bg-amber-500 text-slate-950" : "bg-slate-900 text-amber-400 group-hover:bg-slate-800"
                  }`}
                >
                  <CategoryIcon name={category.name} />
                </span>
                <span className="text-sm font-bold leading-tight text-slate-900">{category.name}</span>
                <span className="text-[11px] text-slate-500">{category.product_count} parts</span>
              </button>
            );
          })}
        </div>
      </section>

      {/* ============================== CATALOGUE ============================== */}
      <section id="catalogue" className="container-page scroll-mt-20 pt-12">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-amber-600">Catalogue</p>
            <h2 className="mt-1 text-2xl font-extrabold tracking-tight text-slate-900">
              {selectedCategoryName ? selectedCategoryName : "Browse all spare parts"}
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Prices and stock are live. Click “Order via chat” to place an order.
            </p>
          </div>
          <button type="button" onClick={openChat} className="btn btn-dark">
            <MessageCircle size={16} /> Can't find a part? Ask the bot
          </button>
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[260px_1fr]">
          {/* ---- Filters sidebar ---- */}
          <aside className="card h-fit p-4 lg:sticky lg:top-20">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Filter size={15} /> Filters
                {activeFilterCount > 0 && (
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800">
                    {activeFilterCount}
                  </span>
                )}
              </h3>
              {activeFilterCount > 0 && (
                <button type="button" onClick={resetFilters} className="text-xs font-semibold text-amber-700 hover:underline">
                  Clear all
                </button>
              )}
            </div>

            <div className="mt-4 space-y-4">
              <div>
                <label className="label" htmlFor="filter-q">Search</label>
                <div className="relative">
                  <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    id="filter-q"
                    value={filters.q}
                    onChange={(event) => {
                      setHeroQuery(event.target.value);
                      patchFilters({ q: event.target.value });
                    }}
                    placeholder="Part name or number"
                    className="input pl-9"
                  />
                </div>
              </div>

              <div>
                <label className="label" htmlFor="filter-category">Category</label>
                <select
                  id="filter-category"
                  value={filters.category_id}
                  onChange={(event) => patchFilters({ category_id: event.target.value })}
                  className="input"
                >
                  <option value="">All categories</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name} ({category.product_count})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="label" htmlFor="filter-brand">Brand</label>
                <select
                  id="filter-brand"
                  value={filters.brand}
                  onChange={(event) => patchFilters({ brand: event.target.value })}
                  className="input"
                >
                  <option value="">All brands</option>
                  {(filterMeta?.brands || []).map((brand) => (
                    <option key={brand} value={brand}>
                      {brand}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-1">
                <div>
                  <label className="label" htmlFor="filter-company">Vehicle brand</label>
                  <select
                    id="filter-company"
                    value={filters.vehicle_company}
                    onChange={(event) =>
                      patchFilters({ vehicle_company: event.target.value, vehicle_model: "" })
                    }
                    className="input"
                  >
                    <option value="">Any vehicle</option>
                    {(filterMeta?.vehicles || []).map((group) => (
                      <option key={group.company} value={group.company}>
                        {group.company}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="label" htmlFor="filter-model">Model</label>
                  <select
                    id="filter-model"
                    value={filters.vehicle_model}
                    disabled={!filters.vehicle_company}
                    onChange={(event) => patchFilters({ vehicle_model: event.target.value })}
                    className="input"
                  >
                    <option value="">{filters.vehicle_company ? "All models" : "Pick a brand first"}</option>
                    {vehicleModels.map((model) => (
                      <option key={model} value={model}>
                        {model}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="label" htmlFor="filter-sort">Sort by</label>
                <select
                  id="filter-sort"
                  value={filters.sort}
                  onChange={(event) => patchFilters({ sort: event.target.value })}
                  className="input"
                >
                  <option value="relevance">Relevance</option>
                  <option value="price_asc">Price: Low to High</option>
                  <option value="price_desc">Price: High to Low</option>
                  <option value="name">Name (A–Z)</option>
                  <option value="newest">Newest first</option>
                </select>
              </div>

              <label className="flex cursor-pointer items-center gap-2.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={filters.in_stock}
                  onChange={(event) => patchFilters({ in_stock: event.target.checked })}
                  className="h-4 w-4 rounded border-slate-300 text-amber-500 focus:ring-amber-500"
                />
                In-stock only
              </label>

              {(filterMeta?.min_price || filterMeta?.max_price) && (
                <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
                  Price range:{" "}
                  <span className="font-semibold text-slate-700">
                    ₹{Number(filterMeta.min_price).toLocaleString("en-IN")} – ₹
                    {Number(filterMeta.max_price).toLocaleString("en-IN")}
                  </span>
                </p>
              )}
            </div>
          </aside>

          {/* ---- Products grid ---- */}
          <div className="min-w-0">
            <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-slate-600">
              <PackageSearch size={16} className="text-slate-400" />
              {loading ? (
                <span>Loading products…</span>
              ) : (
                <span>
                  Showing <span className="font-bold text-slate-900">{data.items.length}</span> of{" "}
                  <span className="font-bold text-slate-900">{data.total}</span> products
                  {filters.q.trim() ? ` for “${filters.q.trim()}”` : ""}
                </span>
              )}
              {activeFilterCount > 0 && (
                <button
                  type="button"
                  onClick={resetFilters}
                  className="ml-auto inline-flex items-center gap-1 rounded-full bg-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-300"
                >
                  <X size={12} /> Clear filters
                </button>
              )}
            </div>

            {error && <ErrorBanner message={error} onRetry={() => setReloadKey((k) => k + 1)} />}

            {loading ? (
              <Spinner label="Fetching live catalogue…" className="card py-24" />
            ) : data.items.length === 0 ? (
              <div className="card">
                <EmptyState
                  icon={PackageSearch}
                  title="No matching parts found"
                  hint="Try changing the filters or ask the chatbot — if the part isn't in the catalogue, we'll pass your request on to the admin."
                  action={
                    <div className="flex flex-wrap justify-center gap-2">
                      <button type="button" onClick={resetFilters} className="btn btn-outline btn-sm">
                        Clear filters
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          openWithMessage(filters.q.trim() || `${filters.vehicle_company} ${filters.vehicle_model}`.trim())
                        }
                        className="btn btn-dark btn-sm"
                      >
                        <MessageCircle size={14} /> Ask the chatbot
                      </button>
                    </div>
                  }
                />
              </div>
            ) : (
              <>
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                  {data.items.map((product) => (
                    <ProductCard
                      key={product.id}
                      product={product}
                      onCategoryClick={(categoryId) => selectCategory(categoryId)}
                    />
                  ))}
                </div>
                <div className="card mt-6">
                  <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
                </div>
              </>
            )}
          </div>
        </div>
      </section>

      {/* ============================== HOW IT WORKS ============================== */}
      <section className="container-page pt-16">
        <div className="overflow-hidden rounded-3xl bg-slate-900 text-white">
          <div className="grid gap-8 p-8 lg:grid-cols-[1fr_1.2fr] lg:p-10">
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-amber-400">How it works</p>
              <h2 className="mt-2 text-2xl font-extrabold leading-tight sm:text-3xl">
                Ask, confirm, and get it delivered.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-300">
                The chatbot first understands your vehicle and part, then finds an exact match in the live catalogue.
                It never guesses price or stock — it tells you exactly what is in the database.
              </p>
              <button type="button" onClick={openChat} className="btn-primary mt-6">
                Start chatting <ArrowRight size={16} />
              </button>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              {[
                {
                  icon: MessageCircle,
                  step: "01",
                  title: "Tell us the part you need",
                  text: "“Splendor brake shoe”, “AP-CLP-1037”, or “Activa 6G engine oil” — in English or Hinglish.",
                },
                {
                  icon: BadgeCheck,
                  step: "02",
                  title: "Pick the right option",
                  text: "The bot shows compatible parts with price and live stock. Select one by its number.",
                },
                {
                  icon: Truck,
                  step: "03",
                  title: "Confirm your order",
                  text: "Share quantity, name, mobile and delivery/pickup. You get your Order ID instantly.",
                },
                {
                  icon: PackageSearch,
                  step: "04",
                  title: "Track it",
                  text: "Check live status in chat or on the Track Order page with your Order ID + mobile.",
                },
              ].map((item) => (
                <div key={item.step} className="rounded-2xl border border-white/10 bg-white/5 p-4">
                  <div className="flex items-center justify-between">
                    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-400 text-slate-950">
                      <item.icon size={18} />
                    </span>
                    <span className="text-xs font-bold text-slate-500">{item.step}</span>
                  </div>
                  <p className="mt-3 text-sm font-bold">{item.title}</p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-400">{item.text}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ============================== TRACK CTA ============================== */}
      <section className="container-page pt-12">
        <div className="card flex flex-col items-start justify-between gap-4 p-6 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-slate-900 text-amber-400">
              <CheckCircle2 size={20} />
            </span>
            <div>
              <h3 className="text-base font-bold text-slate-900">Already placed an order?</h3>
              <p className="mt-0.5 text-sm text-slate-500">
                Check live status with your Order ID and registered mobile number — no login required.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/track" className="btn btn-dark">
              <PackageSearch size={16} /> Track Order
            </Link>
            <button
              type="button"
              onClick={() => openWithMessage("Track my order")}
              className="btn btn-outline"
            >
              <Bike size={16} /> Ask in chat
            </button>
          </div>
        </div>
      </section>

      <Footer />
    </div>
  );
}
