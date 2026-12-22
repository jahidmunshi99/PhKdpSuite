"""KDP English-language marketplaces supported by the data engine."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Marketplace:
    code: str
    name: str
    domain: str
    marketplace_id: str
    currency: str
    language: str

    @property
    def base_url(self) -> str:
        return f"https://www.{self.domain}"

    @property
    def autocomplete_urls(self) -> list[str]:
        # The marketplace's own completion host first, the global host as fallback.
        own = f"https://completion.{self.domain}/api/2017/suggestions"
        fallback = "https://completion.amazon.com/api/2017/suggestions"
        return [own] if own == fallback else [own, fallback]


MARKETPLACES: dict[str, Marketplace] = {
    "US": Marketplace("US", "United States", "amazon.com", "ATVPDKIKX0DER", "USD", "en_US"),
    "UK": Marketplace("UK", "United Kingdom", "amazon.co.uk", "A1F83G8C2ARO7P", "GBP", "en_GB"),
    "CA": Marketplace("CA", "Canada", "amazon.ca", "A2EUQ1WTGCTBG2", "CAD", "en_CA"),
    "AU": Marketplace("AU", "Australia", "amazon.com.au", "A39IBJ37TRP1C6", "AUD", "en_AU"),
    "IN": Marketplace("IN", "India", "amazon.in", "A21TJRUUN4KGV", "INR", "en_IN"),
}


def get_marketplace(code: str) -> Marketplace:
    try:
        return MARKETPLACES[code.upper()]
    except KeyError as exc:
        supported = ", ".join(MARKETPLACES)
        raise ValueError(f"Unsupported marketplace '{code}'. Supported: {supported}") from exc
