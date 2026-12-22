"""KDP royalty and printing-cost rules, as published on Amazon's own KDP help pages
(kdp.amazon.com/help, topics G200634560, G201834330, G201834340, G77F3WPD3KQLJTFS,
GHT976ZKSKUXBB6H, A29FL26OKE7R7B -- checked November 2026).

Kept as plain data + pure functions so the numbers are easy to re-check against KDP's
pages later (Amazon does change these -- the paperback/hardcover 50%/60% tiers were
introduced 10 June 2025, and the eBook 70% band was widened from $9.99 to $12.99 on
7 July 2026).

Supported marketplaces here are the 5 this app already tracks (US, UK, CA, AU, IN).
Notes on gaps, confirmed directly from KDP's help pages:
- amazon.in does not support paperback or hardcover distribution at all -- eBook only.
- Amazon.ca is not a primary hardcover marketplace (a hardcover is only listed there by
  also being available on Amazon.com) and Amazon.com.au's hardcover printing-cost table
  isn't published alongside US/UK's -- so hardcover here only covers US and UK, where
  the numbers are confirmed. Paperback and eBook cover all 4 / 5 marketplaces.
"""
from dataclasses import dataclass

# ---------- eBook ----------

@dataclass(frozen=True)
class EbookBand:
    currency: str
    band70_min: float
    band70_max: float
    band35_min: float
    band35_max: float
    delivery_rate_per_mb: float
    delivery_min: float


EBOOK_BANDS: dict[str, EbookBand] = {
    "US": EbookBand("USD", 2.99, 12.99, 0.99, 200.00, 0.15, 0.01),
    "UK": EbookBand("GBP", 1.77, 12.99, 0.77, 150.00, 0.10, 0.01),
    "CA": EbookBand("CAD", 2.99, 12.99, 0.99, 200.00, 0.15, 0.01),
    "AU": EbookBand("AUD", 3.99, 15.99, 0.99, 220.00, 0.15, 0.01),
    "IN": EbookBand("INR", 99.00, 599.00, 49.00, 10999.00, 7.00, 1.00),
}

# ---------- Paperback printing cost ----------
# Each entry: flat price up to `flat_max_pages` (from 24 pages), then fixed + per-page
# above that, up to 828 pages. (fixed, per_page) tuples are keyed by trim size.

PAPERBACK_BLACK_INK = {
    "US": {"flat_max_pages": 110, "flat": {"regular": 2.30, "large": 2.84},
           "formula": {"regular": (1.00, 0.012), "large": (1.00, 0.017)}},
    "UK": {"flat_max_pages": 110, "flat": {"regular": 1.93, "large": 2.15},
           "formula": {"regular": (0.85, 0.010), "large": (0.85, 0.012)}},
    "CA": {"flat_max_pages": 110, "flat": {"regular": 2.99, "large": 3.53},
           "formula": {"regular": (1.26, 0.016), "large": (1.26, 0.021)}},
    "AU": {"flat_max_pages": 108, "flat": {"regular": 4.74, "large": 5.28},
           "formula": {"regular": (2.42, 0.022), "large": (2.42, 0.027)}},
}

# Premium color: flat up to 40 pages, formula from 42-828.
PAPERBACK_PREMIUM_COLOR = {
    "US": {"flat_max_pages": 40, "flat": {"regular": 3.60, "large": 4.20},
           "formula": {"regular": (1.00, 0.065), "large": (1.00, 0.080)}},
    "UK": {"flat_max_pages": 40, "flat": {"regular": 2.59, "large": 3.24},
           "formula": {"regular": (0.85, 0.0435), "large": (0.85, 0.0598)}},
    "CA": {"flat_max_pages": 40, "flat": {"regular": 4.66, "large": 5.26},
           "formula": {"regular": (1.26, 0.085), "large": (1.26, 0.100)}},
    "AU": {"flat_max_pages": 40, "flat": {"regular": 5.82, "large": 6.42},
           "formula": {"regular": (2.42, 0.085), "large": (2.42, 0.100)}},
}

# Standard color: formula only, 72-600 pages. Not offered on Amazon.com.au.
PAPERBACK_STANDARD_COLOR = {
    "US": {"regular": (1.00, 0.0255), "large": (1.00, 0.0402)},
    "UK": {"regular": (0.85, 0.020), "large": (0.85, 0.027)},
    "CA": {"regular": (1.26, 0.037), "large": (1.26, 0.052)},
}

PAPERBACK_ROYALTY_THRESHOLD = {  # (price <= this -> 50%, price >= the other -> 60%)
    "US": (9.98, 9.99), "UK": (7.98, 7.99), "CA": (13.98, 13.99), "AU": (13.98, 13.99),
}
PAPERBACK_MAX_PRICE = {"US": 250.0, "UK": 250.0, "CA": 350.0, "AU": 350.0}
PAPERBACK_MIN_PAGES, PAPERBACK_MAX_PAGES = 24, 828

# ---------- Hardcover printing cost (US & UK only -- see module docstring) ----------

HARDCOVER_BLACK_INK = {
    "US": {"flat_max_pages": 108, "flat": {"regular": 6.80, "large": 7.49},
           "formula": {"regular": (5.65, 0.012), "large": (5.65, 0.017)}},
    "UK": {"flat_max_pages": 108, "flat": {"regular": 5.23, "large": 5.45},
           "formula": {"regular": (4.15, 0.010), "large": (4.15, 0.012)}},
}
HARDCOVER_PREMIUM_COLOR = {  # formula only, 75-550 pages, no flat tier
    "US": {"regular": (5.65, 0.065), "large": (5.65, 0.080)},
    "UK": {"regular": (4.15, 0.045), "large": (4.15, 0.060)},
}
HARDCOVER_ROYALTY_THRESHOLD = {"US": (9.98, 9.99), "UK": (7.98, 7.99)}
HARDCOVER_MAX_PRICE = {"US": 250.0, "UK": 250.0}
HARDCOVER_MIN_PAGES, HARDCOVER_MAX_PAGES = 75, 550


def ebook_calc(marketplace: str, list_price: float, royalty_option: str, file_size_mb: float) -> dict:
    if marketplace not in EBOOK_BANDS:
        raise ValueError(f"eBook pricing isn't set up for marketplace '{marketplace}'.")
    band = EBOOK_BANDS[marketplace]
    warnings: list[str] = []
    if royalty_option == "70":
        if not (band.band70_min <= list_price <= band.band70_max):
            warnings.append(
                f"The 70% royalty option needs a list price between {band.band70_min} and "
                f"{band.band70_max} {band.currency} here; Amazon would fall back to the 35% option "
                "outside that range."
            )
        delivery_cost = max(band.delivery_min, round(file_size_mb * band.delivery_rate_per_mb, 2))
        rate = 0.70
        royalty = round(rate * list_price - delivery_cost, 2)
    elif royalty_option == "35":
        if not (band.band35_min <= list_price <= band.band35_max):
            warnings.append(
                f"The 35% royalty option's list price should be roughly between {band.band35_min} "
                f"and {band.band35_max} {band.currency} here (the exact minimum rises slightly for "
                "larger files)."
            )
        delivery_cost = 0.0
        rate = 0.35
        royalty = round(rate * list_price, 2)
    else:
        raise ValueError("royalty_option must be '70' or '35'.")
    return {
        "currency": band.currency, "list_price": list_price, "royalty_rate": rate,
        "delivery_cost": delivery_cost, "royalty_per_sale": royalty, "warnings": warnings,
        "band70": [band.band70_min, band.band70_max], "band35": [band.band35_min, band.band35_max],
    }


def _tiered_printing_cost(table: dict, page_count: int, trim_size: str) -> float:
    if trim_size not in ("regular", "large"):
        raise ValueError("trim_size must be 'regular' or 'large'.")
    if page_count <= table["flat_max_pages"]:
        return table["flat"][trim_size]
    fixed, per_page = table["formula"][trim_size]
    return round(fixed + page_count * per_page, 2)


def paperback_printing_cost(marketplace: str, page_count: int, ink_type: str, trim_size: str,
                            color_tier: str | None = None) -> float:
    if page_count < PAPERBACK_MIN_PAGES or page_count > PAPERBACK_MAX_PAGES:
        raise ValueError(f"Paperback page count must be between {PAPERBACK_MIN_PAGES} and {PAPERBACK_MAX_PAGES}.")
    if ink_type == "black":
        if marketplace not in PAPERBACK_BLACK_INK:
            raise ValueError(f"Black ink paperback pricing isn't set up for '{marketplace}'.")
        return _tiered_printing_cost(PAPERBACK_BLACK_INK[marketplace], page_count, trim_size)
    if ink_type == "color":
        if color_tier == "premium":
            if marketplace not in PAPERBACK_PREMIUM_COLOR:
                raise ValueError(f"Premium color paperback pricing isn't set up for '{marketplace}'.")
            return _tiered_printing_cost(PAPERBACK_PREMIUM_COLOR[marketplace], page_count, trim_size)
        if color_tier == "standard":
            if marketplace not in PAPERBACK_STANDARD_COLOR:
                raise ValueError(f"Standard color paperbacks aren't offered on '{marketplace}'.")
            fixed, per_page = PAPERBACK_STANDARD_COLOR[marketplace][trim_size]
            return round(fixed + page_count * per_page, 2)
        raise ValueError("color_tier must be 'premium' or 'standard' when ink_type is 'color'.")
    raise ValueError("ink_type must be 'black' or 'color'.")


def hardcover_printing_cost(marketplace: str, page_count: int, ink_type: str, trim_size: str) -> float:
    if page_count < HARDCOVER_MIN_PAGES or page_count > HARDCOVER_MAX_PAGES:
        raise ValueError(f"Hardcover page count must be between {HARDCOVER_MIN_PAGES} and {HARDCOVER_MAX_PAGES}.")
    if ink_type == "black":
        if marketplace not in HARDCOVER_BLACK_INK:
            raise ValueError(f"Hardcover isn't set up for '{marketplace}' here (confirmed data covers US and UK only).")
        return _tiered_printing_cost(HARDCOVER_BLACK_INK[marketplace], page_count, trim_size)
    if ink_type == "color":
        if marketplace not in HARDCOVER_PREMIUM_COLOR:
            raise ValueError(f"Hardcover isn't set up for '{marketplace}' here (confirmed data covers US and UK only).")
        fixed, per_page = HARDCOVER_PREMIUM_COLOR[marketplace][trim_size]
        return round(fixed + page_count * per_page, 2)
    raise ValueError("ink_type must be 'black' or 'color'.")


def _royalty_rate_for_tier(marketplace: str, list_price: float, threshold_table: dict) -> float:
    thr50, thr60 = threshold_table[marketplace]
    return 0.60 if list_price >= thr60 else 0.50


def print_royalty(marketplace: str, list_price: float, printing_cost: float, threshold_table: dict,
                  expanded_distribution: bool = False) -> tuple[float, float]:
    if expanded_distribution:
        if marketplace not in ("US", "UK"):
            raise ValueError("Expanded Distribution needs US or UK distribution rights.")
        rate = 0.40
    else:
        rate = _royalty_rate_for_tier(marketplace, list_price, threshold_table)
    royalty = round(rate * list_price - printing_cost, 2)
    return rate, royalty


def min_list_price(marketplace: str, printing_cost: float, threshold_table: dict) -> float:
    thr50, thr60 = threshold_table[marketplace]
    candidate60 = printing_cost / 0.60
    if candidate60 >= thr60:
        return round(candidate60, 2)
    candidate50 = printing_cost / 0.50
    return round(max(candidate50, 0.01), 2)
