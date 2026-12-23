"""Generate lightweight category SVG images served at /static/products/<slug>.svg.

Run from the backend/ directory:
    python scripts/generate_images.py
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.seed_data import CATEGORIES  # noqa: E402
from app.utils import slugify  # noqa: E402

OUT_DIR = ROOT / "app" / "static" / "products"

# (background gradient start, end, accent)
PALETTE = [
    ("#0f172a", "#1e293b", "#f59e0b"),
    ("#111827", "#1f2937", "#fb923c"),
    ("#0b1220", "#172554", "#38bdf8"),
    ("#0f172a", "#312e81", "#a78bfa"),
    ("#111827", "#3f1d1d", "#f87171"),
    ("#0b1220", "#064e3b", "#34d399"),
    ("#0f172a", "#3b0764", "#e879f9"),
    ("#111827", "#422006", "#fbbf24"),
    ("#0b1220", "#0c4a6e", "#22d3ee"),
    ("#0f172a", "#1e1b4b", "#818cf8"),
    ("#111827", "#4c1d95", "#c084fc"),
    ("#0b1220", "#134e4a", "#2dd4bf"),
]


def gear_group(accent: str) -> str:
    teeth = "".join(
        f'<rect x="-9" y="-92" width="18" height="24" rx="4" transform="rotate({i * 45})"/>'
        for i in range(8)
    )
    return (
        f'<g transform="translate(300 172)">'
        f'<g fill="{accent}" opacity="0.95">{teeth}</g>'
        f'<circle r="62" fill="none" stroke="{accent}" stroke-width="14"/>'
        f'<circle r="26" fill="none" stroke="{accent}" stroke-width="10" opacity="0.8"/>'
        f"</g>"
    )


def build_svg(name: str, index: int) -> str:
    bg1, bg2, accent = PALETTE[index % len(PALETTE)]
    label = escape(name)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 450" width="600" height="450" role="img" aria-label="{label}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{bg1}"/>
      <stop offset="1" stop-color="{bg2}"/>
    </linearGradient>
  </defs>
  <rect width="600" height="450" fill="url(#bg)"/>
  <circle cx="530" cy="50" r="160" fill="{accent}" opacity="0.10"/>
  <circle cx="60" cy="430" r="130" fill="{accent}" opacity="0.08"/>
  <g opacity="0.25" stroke="#ffffff" stroke-width="1">
    <line x1="0" y1="60" x2="600" y2="60"/>
    <line x1="0" y1="390" x2="600" y2="390"/>
  </g>
  {gear_group(accent)}
  <text x="300" y="322" text-anchor="middle" font-family="Segoe UI, Arial, Helvetica, sans-serif" font-size="40" font-weight="700" fill="#ffffff">{label}</text>
  <text x="300" y="362" text-anchor="middle" font-family="Segoe UI, Arial, Helvetica, sans-serif" font-size="17" letter-spacing="4" fill="{accent}">AUTOPARTS HUB</text>
  <text x="300" y="398" text-anchor="middle" font-family="Segoe UI, Arial, Helvetica, sans-serif" font-size="14" fill="#94a3b8">Genuine spare parts</text>
</svg>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for index, category in enumerate(CATEGORIES):
        slug = slugify(category["name"])
        (OUT_DIR / f"{slug}.svg").write_text(build_svg(category["name"], index), encoding="utf-8")
    # Generic fallback image
    (OUT_DIR / "generic.svg").write_text(build_svg("Spare Parts", 0), encoding="utf-8")
    print(f"Generated {len(CATEGORIES) + 1} SVG images in {OUT_DIR}")


if __name__ == "__main__":
    main()
