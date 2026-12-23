"""Small shared helpers."""
import re


def slugify(text: str) -> str:
    """Lowercase, hyphen-separated slug (ASCII)."""
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug or "item"


def compact(text: str) -> str:
    """Remove every non-alphanumeric character and lowercase (for part-number matching)."""
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def format_inr(value: float) -> str:
    """Format a number in Indian digit grouping, e.g. 123456.5 -> '1,23,456.50'."""
    try:
        whole, _, frac = f"{float(value):.2f}".partition(".")
        negative = whole.startswith("-")
        whole = whole.lstrip("-")
        if len(whole) > 3:
            last3 = whole[-3:]
            rest = whole[:-3]
            groups = []
            while len(rest) > 2:
                groups.insert(0, rest[-2:])
                rest = rest[:-2]
            if rest:
                groups.insert(0, rest)
            whole = ",".join(groups) + "," + last3
        return f"{'-' if negative else ''}{whole}.{frac}"
    except (TypeError, ValueError):
        return str(value)
