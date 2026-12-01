"""Exemple JSON pentru Personal Investment Dashboard API v1.

Sursă unică pentru exemplele din OpenAPI (main.py) și din SOLUTION.md.
Valorile sunt ilustrative. Momentul de referință: 2026-12-01T15:00:30Z (marți, zi de
tranzacționare), imediat după o sincronizare reușită a prețurilor la 15:00:00Z.

Regula de actualitate (ageSeconds = momentul citirii - providerTime):
    până la 960 s (16 min)  -> current
    între 960 s și 1200 s   -> stale
    peste 1200 s (20 min)   -> unavailable (tooOld)
"""
import base64
import json


def make_cursor(change_pct_abs: float, avg_volume: int, symbol: str) -> str:
    """Cursor opac: ultimul element al paginii (cheie de sortare, volum, simbol)."""
    raw = json.dumps({"k": change_pct_abs, "v": avg_volume, "s": symbol}, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


CURSOR_MSFT = make_cursor(1.83, 22000000, "MSFT")

# ------------------------------------------------------------------ prețuri
PRICE_NVDA = {
    "lastPrice": 188.40, "changeAbs": 5.90, "changePct": 3.23,
    "providerTime": "2026-12-01T14:45:00Z", "syncTime": "2026-12-01T15:00:00Z",
    "state": "current", "ageSeconds": 930, "unavailableReason": None,
}
PRICE_TSLA = {
    "lastPrice": 352.10, "changeAbs": -10.70, "changePct": -2.95,
    "providerTime": "2026-12-01T14:45:00Z", "syncTime": "2026-12-01T15:00:00Z",
    "state": "current", "ageSeconds": 930, "unavailableReason": None,
}
PRICE_MSFT_STALE = {
    "lastPrice": 478.30, "changeAbs": -8.90, "changePct": -1.83,
    "providerTime": "2026-12-01T14:42:00Z", "syncTime": "2026-12-01T14:57:00Z",
    "state": "stale", "ageSeconds": 1110, "unavailableReason": None,
}
PRICE_AAPL = {
    "lastPrice": 281.40, "changeAbs": 1.40, "changePct": 0.50,
    "providerTime": "2026-12-01T14:45:00Z", "syncTime": "2026-12-01T15:00:00Z",
    "state": "current", "ageSeconds": 930, "unavailableReason": None,
}
PRICE_DELISTED = {
    "lastPrice": None, "changeAbs": None, "changePct": None,
    "providerTime": None, "syncTime": None,
    "state": "unavailable", "ageSeconds": None, "unavailableReason": "delisted",
}
PRICE_TOO_OLD = {
    "lastPrice": None, "changeAbs": None, "changePct": None,
    "providerTime": "2026-12-01T14:35:00Z", "syncTime": "2026-12-01T14:50:00Z",
    "state": "unavailable", "ageSeconds": 1530, "unavailableReason": "tooOld",
}
PRICE_NO_PRICE = {
    "lastPrice": None, "changeAbs": None, "changePct": None,
    "providerTime": None, "syncTime": None,
    "state": "unavailable", "ageSeconds": None, "unavailableReason": "noPriceReceived",
}
PRICE_NVDA_AFTER_ADD = dict(PRICE_NVDA, ageSeconds=950)  # citit la 15:00:50Z

# ------------------------------------------------------------------ Acțiuni
S_NVDA = {"symbol": "NVDA", "companyName": "NVIDIA Corporation", "exchange": "NASDAQ",
          "sector": "Technology", "active": True, "marketCap": 4580000000000, "price": PRICE_NVDA}
S_TSLA = {"symbol": "TSLA", "companyName": "Tesla, Inc.", "exchange": "NASDAQ",
          "sector": "Consumer Discretionary", "active": True, "marketCap": 1170000000000, "price": PRICE_TSLA}
S_MSFT = {"symbol": "MSFT", "companyName": "Microsoft Corporation", "exchange": "NASDAQ",
          "sector": "Technology", "active": True, "marketCap": 3560000000000, "price": PRICE_MSFT_STALE}

PAGE_TRENDING = {
    "items": [S_NVDA, S_TSLA, S_MSFT],
    "page": {"limit": 3, "nextCursor": CURSOR_MSFT, "totalItems": 4973},
}
# GET /api/v1/stocks?sector=Technology&minMarketCap=1000000000000&limit=2
# Potriviri (în ordinea trending): NVDA, MSFT, AAPL -> prima pagină are 2 din 3.
PAGE_FILTERED = {
    "items": [S_NVDA, S_MSFT],
    "page": {"limit": 2, "nextCursor": CURSOR_MSFT, "totalItems": 3},
}
PAGE_EMPTY = {"items": [], "page": {"limit": 20, "nextCursor": None, "totalItems": 0}}

DETAIL_NVDA = {
    "symbol": "NVDA", "companyName": "NVIDIA Corporation", "exchange": "NASDAQ",
    "sector": "Technology", "industry": "Semiconductors", "currency": "USD",
    "active": True, "listingDate": "1999-01-22", "marketCap": 4580000000000,
    "week52Low": 86.62, "week52High": 212.19, "avgVolume": 180000000,
}

PRICE_RESPONSE_CURRENT = {"symbol": "NVDA", "currency": "USD", "price": PRICE_NVDA}
PRICE_RESPONSE_UNAVAILABLE = {"symbol": "NVDA", "currency": "USD", "price": PRICE_TOO_OLD}

HISTORY_NVDA = {
    "symbol": "NVDA", "currency": "USD", "range": "1M", "granularity": "1d",
    "points": [
        {"date": "2026-11-27", "open": 181.20, "high": 183.90, "low": 180.70, "close": 182.10, "volume": 98400000},
        {"date": "2026-11-30", "open": 182.30, "high": 184.10, "low": 181.60, "close": 182.50, "volume": 171300000},
    ],
    "lastPointDate": "2026-11-30",
    "sourceSyncedAt": "2026-11-30T21:35:00Z",
    "stale": False,
}
HISTORY_EMPTY = {
    "symbol": "NEWC", "currency": "USD", "range": "1Y", "granularity": "1d",
    "points": [], "lastPointDate": None, "sourceSyncedAt": None, "stale": False,
}

# ------------------------------------------------------------------ Watchlist
W_AAPL = {"symbol": "AAPL", "companyName": "Apple Inc.", "exchange": "NASDAQ",
          "active": True, "addedAt": "2026-11-12T08:41:19Z", "price": PRICE_AAPL}
W_OLDC = {"symbol": "OLDC", "companyName": "Old Corp Holdings", "exchange": "NYSE",
          "active": False, "addedAt": "2026-10-30T17:02:44Z", "price": PRICE_DELISTED}
WATCHLIST_PAGE = {"items": [W_AAPL, W_OLDC],
                  "page": {"limit": 50, "nextCursor": None, "totalItems": 2}}
WATCHLIST_EMPTY = {"items": [], "page": {"limit": 50, "nextCursor": None, "totalItems": 0}}

ADD_REQUEST = {"symbol": "NVDA"}
ADD_RESPONSE = {"symbol": "NVDA", "companyName": "NVIDIA Corporation", "exchange": "NASDAQ",
                "active": True, "addedAt": "2026-12-01T15:00:50Z", "price": PRICE_NVDA_AFTER_ADD}


# ------------------------------------------------------------------ erori
def err(code, message, details=None, request_id="req_7c1f9a"):
    return {"error": {"code": code, "message": message, "details": details, "requestId": request_id}}


ERR_VALIDATION = err("validation_error", "Cererea conține valori invalide.",
                     [{"field": "limit", "issue": "trebuie să fie între 1 și 100"}])
ERR_VALIDATION_BODY = err("validation_error", "Cererea conține valori invalide.",
                          [{"field": "ownerId", "issue": "câmp necunoscut: proprietarul se obține din autentificare"}],
                          "req_2b90de")
ERR_UNAUTH = err("unauthenticated", "Token lipsă, invalid sau expirat.", None, "req_41aa07")
ERR_FORBIDDEN = err("forbidden", "Tokenul nu are permisiunea watchlist:write.", None, "req_9d03c5")
ERR_NOT_FOUND = err("stock_not_found", "Nu există nicio Acțiune cu simbolul ZZZZ.", None, "req_e5120b")
ERR_RATE = err("rate_limited", "Prea multe cereri. Reîncearcă după Retry-After.", None, "req_0f77a3")
ERR_UNAVAILABLE = err("temporarily_unavailable", "Datele nu pot fi citite acum. Reîncearcă.", None, "req_a6c819")
