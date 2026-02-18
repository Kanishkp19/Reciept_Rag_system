"""
CurrencyNormalizer — Static multi-currency → KRW conversion.

Supports: KRW (Korean Won), IDR (Indonesian Rupiah), USD (US Dollar).
Uses static rates to avoid network dependency and startup failures.

Usage:
    cn = CurrencyNormalizer()
    krw = cn.normalize_to_krw(52_000, "IDR")   # → ~4420
    currency = cn.detect_currency("Rp. 52,000") # → "IDR"
    krw_threshold = cn.query_threshold_to_krw("$50")  # → 67500
"""
import re
from typing import Optional
from app.utils.logger import get_logger

logger = get_logger()


# Static exchange rates (as of early 2026, conservative estimates)
_RATES_TO_KRW: dict[str, float] = {
    "KRW": 1.0,
    "IDR": 0.085,    # 1 IDR ≈ 0.085 KRW
    "USD": 1_350.0,  # 1 USD ≈ 1,350 KRW
    "EUR": 1_450.0,  # 1 EUR ≈ 1,450 KRW
    "JPY": 9.0,      # 1 JPY ≈ 9 KRW
    "CNY": 185.0,    # 1 CNY ≈ 185 KRW
}

# Currency detection patterns (order matters — more specific first)
_CURRENCY_PATTERNS: list[tuple[str, str]] = [
    (r'\bUSD\b|\$\s*\d', "USD"),
    (r'\bEUR\b|€\s*\d', "EUR"),
    (r'\bJPY\b|¥\s*\d', "JPY"),
    (r'\bCNY\b', "CNY"),
    (r'\bRp\.?\s*\d|\bIDR\b', "IDR"),
    (r'\bKRW\b|₩', "KRW"),
]

# Query-level currency symbol patterns (for price filter normalization)
_QUERY_CURRENCY_RE = re.compile(
    r'(?P<symbol>\$|€|¥|₩|Rp\.?|USD|EUR|JPY|CNY|KRW|IDR)\s*(?P<amount>[\d,]+)',
    re.IGNORECASE,
)


class CurrencyNormalizer:
    """
    Normalize monetary amounts from multiple currencies to KRW.

    All prices are stored internally in KRW so that cross-currency
    queries like "show receipts above $50" work correctly.
    """

    _SYMBOL_MAP: dict[str, str] = {
        "$": "USD", "€": "EUR", "¥": "JPY", "₩": "KRW",
        "rp": "IDR", "rp.": "IDR",
        "usd": "USD", "eur": "EUR", "jpy": "JPY",
        "cny": "CNY", "krw": "KRW", "idr": "IDR",
    }

    def normalize_to_krw(self, amount: float, currency: str) -> float:
        """
        Convert an amount in the given currency to KRW.

        Args:
            amount: Monetary value in source currency.
            currency: ISO 4217 code (e.g. "USD", "IDR", "KRW").

        Returns:
            Equivalent value in KRW (float).
        """
        rate = _RATES_TO_KRW.get(currency.upper(), 1.0)
        result = amount * rate
        if currency.upper() != "KRW":
            logger.debug(f"Currency: {amount} {currency} → {result:.0f} KRW (rate={rate})")
        return result

    def detect_currency(self, text: str) -> str:
        """
        Detect the currency used in a receipt text snippet.

        Args:
            text: Raw receipt text.

        Returns:
            ISO 4217 currency code (defaults to "KRW" if undetected).
        """
        for pattern, currency in _CURRENCY_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return currency
        return "KRW"  # Default for Korean receipts

    def normalize_receipt_total(self, total: Optional[float], text: str) -> tuple[float, str]:
        """
        Detect currency from receipt text and return (krw_total, detected_currency).

        Args:
            total: Raw total amount extracted from receipt.
            text: Full receipt text (used for currency detection).

        Returns:
            Tuple of (krw_total, currency_code).
        """
        if total is None:
            return (None, "KRW")
        currency = self.detect_currency(text)
        return (self.normalize_to_krw(total, currency), currency)

    def query_threshold_to_krw(self, query: str) -> Optional[dict]:
        """
        Extract and normalize any currency-prefixed amount in a query to KRW.

        Example:
            "$50"   → {"amount_krw": 67500, "original": "$50", "currency": "USD"}
            "50000" → None (no currency prefix, assume KRW already)

        Args:
            query: User query string.

        Returns:
            Dict with normalized amount, or None if no currency symbol found.
        """
        match = _QUERY_CURRENCY_RE.search(query)
        if not match:
            return None

        symbol = match.group("symbol").lower().rstrip(".")
        raw_amount = float(match.group("amount").replace(",", ""))
        currency = self._SYMBOL_MAP.get(symbol, "KRW")
        krw_amount = self.normalize_to_krw(raw_amount, currency)

        return {
            "amount_krw": krw_amount,
            "original": match.group(0),
            "currency": currency,
        }

    @staticmethod
    def supported_currencies() -> list[str]:
        """Return list of supported currency codes."""
        return list(_RATES_TO_KRW.keys())

    @staticmethod
    def get_rates() -> dict[str, float]:
        """Return current static exchange rates."""
        return dict(_RATES_TO_KRW)
