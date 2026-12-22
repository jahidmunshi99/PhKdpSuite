"""Pricing Calculator: royalty math for a book at a given price, plus an optional look at
what similar books in the niche are already priced at (pulled from an existing Competitor
Analyzer or Niche Finder report, not a fresh Amazon fetch).

Unlike the other report types in this app, this is pure arithmetic -- there is nothing to
fetch from Amazon, so it runs synchronously and returns its result immediately rather than
going through the Celery queue/progress-polling pattern used by Keyword/Competitor/
Category/Niche/Plan reports.
"""
from app.pricing import rules

FORMATS = ("ebook", "paperback", "hardcover")

# Which marketplaces each format is actually offered on in this calculator, and why.
SUPPORTED_MARKETS = {
    "ebook": ("US", "UK", "CA", "AU", "IN"),
    "paperback": ("US", "UK", "CA", "AU"),
    # Hardcover: confirmed KDP printing-cost data only covers US and UK. Amazon.ca is not
    # a primary hardcover marketplace (hardcover there is sold via the US listing), and
    # Amazon.com.au's hardcover printing-cost table isn't published, so both are left out
    # here rather than guessed at.
    "hardcover": ("US", "UK"),
}

UNSUPPORTED_NOTES = {
    ("paperback", "IN"): "Amazon.in does not support paperback or hardcover distribution -- eBook only.",
    ("hardcover", "IN"): "Amazon.in does not support paperback or hardcover distribution -- eBook only.",
    ("hardcover", "CA"): "Hardcover isn't sold as its own Amazon.ca listing -- KDP lists Canadian hardcover "
                        "sales through the Amazon.com (US) listing instead, so use the US calculation here.",
    ("hardcover", "AU"): "Amazon.com.au's hardcover printing-cost table isn't published by KDP, so this "
                        "calculator can't give a reliable number for Australian hardcover yet -- check "
                        "the KDP pricing page directly before setting a hardcover price there.",
}


def calculate(
    format: str,
    marketplace: str,
    list_price: float,
    *,
    royalty_option: str = "70",
    file_size_mb: float = 1.0,
    page_count: int | None = None,
    ink_type: str = "black",
    color_tier: str | None = None,
    trim_size: str = "regular",
    expanded_distribution: bool = False,
    market_median_price: float | None = None,
) -> dict:
    if format not in FORMATS:
        raise ValueError("format must be 'ebook', 'paperback', or 'hardcover'.")
    marketplace = marketplace.upper()
    if marketplace not in SUPPORTED_MARKETS[format]:
        note = UNSUPPORTED_NOTES.get((format, marketplace))
        raise ValueError(note or f"{format.title()} isn't available for marketplace '{marketplace}' here.")
    if list_price <= 0:
        raise ValueError("Enter a list price greater than 0.")

    out: dict = {"format": format, "marketplace": marketplace, "list_price": list_price}

    if format == "ebook":
        calc = rules.ebook_calc(marketplace, list_price, royalty_option, file_size_mb)
        out.update(calc)
        if royalty_option == "70":
            out["min_list_price"], out["max_list_price"] = calc["band70"]
        else:
            out["min_list_price"], out["max_list_price"] = calc["band35"]
    else:
        if page_count is None:
            raise ValueError("Enter the book's page count.")
        threshold_table = rules.PAPERBACK_ROYALTY_THRESHOLD if format == "paperback" else rules.HARDCOVER_ROYALTY_THRESHOLD
        max_price_table = rules.PAPERBACK_MAX_PRICE if format == "paperback" else rules.HARDCOVER_MAX_PRICE
        if format == "paperback":
            printing_cost = rules.paperback_printing_cost(marketplace, page_count, ink_type, trim_size, color_tier)
        else:
            printing_cost = rules.hardcover_printing_cost(marketplace, page_count, ink_type, trim_size)
            expanded_distribution = False  # not offered for hardcover

        rate, royalty = rules.print_royalty(marketplace, list_price, printing_cost, threshold_table,
                                            expanded_distribution)
        min_price = rules.min_list_price(marketplace, printing_cost, threshold_table)
        max_price = max_price_table[marketplace]
        warnings: list[str] = []
        if list_price < min_price:
            warnings.append(
                f"At this price your royalty would be negative or near zero -- the printing cost alone is "
                f"{printing_cost:.2f}. The lowest price that still earns a 50%+ royalty here is about "
                f"{min_price:.2f}."
            )
        if list_price > max_price:
            warnings.append(f"KDP's maximum list price here is {max_price:.2f}.")
        out.update({
            "currency": rules.EBOOK_BANDS[marketplace].currency if marketplace in rules.EBOOK_BANDS else None,
            "printing_cost": printing_cost, "royalty_rate": rate, "royalty_per_sale": royalty,
            "min_list_price": min_price, "max_list_price": max_price,
            "expanded_distribution": expanded_distribution, "warnings": warnings,
        })

    if market_median_price is not None and market_median_price > 0:
        try:
            at_median = calculate(
                format, marketplace, market_median_price, royalty_option=royalty_option,
                file_size_mb=file_size_mb, page_count=page_count, ink_type=ink_type,
                color_tier=color_tier, trim_size=trim_size, expanded_distribution=expanded_distribution,
            )
            out["market_median_price"] = market_median_price
            out["royalty_at_market_median"] = at_median.get("royalty_per_sale")
            min_price = out.get("min_list_price") or 0
            if market_median_price > min_price:
                out["suggested_price_range"] = {"low": round(min_price, 2), "high": round(market_median_price, 2)}
            else:
                out["suggested_price_range"] = None
                out.setdefault("warnings", []).append(
                    "Competing books in this niche are priced at or below your minimum viable price here -- "
                    "pricing to compete head-on would mean little to no royalty."
                )
        except ValueError:
            pass  # median price fell outside what's calculable for this format/marketplace; skip the comparison

    return out
