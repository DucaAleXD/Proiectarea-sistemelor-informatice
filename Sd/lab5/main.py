"""Personal Investment Dashboard - API HTTP pentru client, versiunea 1.

Fișierul conține DOAR definițiile din care se generează OpenAPI: rute, modele, validare,
erori, autentificare și exemple (exemplele sunt în examples.py). Funcțiile marcate
`NOT IMPLEMENTED` sunt stub-uri: logica reală (citirea din Dashboard Database, validarea
tokenului) nu face parte din laborator și răspunsul lor este 501.

Generare OpenAPI:      python main.py                 (scrie openapi.yaml și openapi.json)
Vizualizare locală:    uvicorn main:app --reload      (documentația la /docs)
"""
from dataclasses import dataclass
import datetime as dt
from enum import Enum
from typing import Any, Optional

from fastapi import Depends, FastAPI, Path, Query, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2AuthorizationCodeBearer, SecurityScopes
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from starlette.exceptions import HTTPException as StarletteHTTPException

import examples as ex

# ====================================================================
# 1. Constante și enumerări
# ====================================================================
SYMBOL_PATTERN = r"^[A-Za-z]{1,5}([.-][A-Za-z])?$"  # ex. NVDA, BRK.B
VALIDATION_MESSAGE = "Cererea conține valori invalide."


class Exchange(str, Enum):
    NYSE = "NYSE"
    NASDAQ = "NASDAQ"


class PriceState(str, Enum):
    """Stare DERIVATĂ (nu se stochează): se calculează din providerTime la fiecare citire."""
    current = "current"          # vechime până la 16 min
    stale = "stale"              # între 16 și 20 min
    unavailable = "unavailable"  # peste 20 min, niciodată primit sau delistat


class UnavailableReason(str, Enum):
    noPriceReceived = "noPriceReceived"
    tooOld = "tooOld"
    delisted = "delisted"


class SortField(str, Enum):
    trending = "trending"
    relevance = "relevance"
    symbol = "symbol"
    name = "name"
    marketCap = "marketCap"
    changePct = "changePct"


class SortOrder(str, Enum):
    asc = "asc"
    desc = "desc"


class HistoryRange(str, Enum):
    m1 = "1M"
    m3 = "3M"
    m6 = "6M"
    y1 = "1Y"
    y2 = "2Y"


class Granularity(str, Enum):
    d1 = "1d"


# ====================================================================
# 2. Modele (câmpuri API în camelCase)
# ====================================================================
class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class ErrorDetail(CamelModel):
    field: str = Field(description="Parametrul sau câmpul invalid.", examples=["limit"])
    issue: str = Field(description="Ce nu este în regulă.", examples=["trebuie să fie între 1 și 100"])


class ErrorBody(CamelModel):
    code: str = Field(
        description="Cod stabil, citibil de program: validation_error, unauthenticated, forbidden, "
                    "stock_not_found, rate_limited, temporarily_unavailable.",
        examples=["validation_error"])
    message: str = Field(description="Mesaj pentru dezvoltator, nu pentru afișare directă.")
    details: Optional[list[ErrorDetail]] = Field(None, description="Detalii pe câmp. Null când nu există.")
    request_id: str = Field(description="Identificator pentru depanare.", examples=["req_7c1f9a"])


class ErrorResponse(CamelModel):
    """Singura structură de eroare a API-ului."""
    error: ErrorBody


class PriceSnapshot(CamelModel):
    """Cel mai recent preț ACCEPTAT de Collector, plus starea derivată."""
    last_price: Optional[float] = Field(None, description="Ultimul preț acceptat, USD. Null când starea este unavailable. Lipsa nu devine niciodată 0.", examples=[188.40])
    change_abs: Optional[float] = Field(None, description="Variația zilnică absolută, USD. Null când starea este unavailable.", examples=[5.90])
    change_pct: Optional[float] = Field(None, description="Variația zilnică în procente (3.23 înseamnă 3.23%). Null când starea este unavailable.", examples=[3.23])
    provider_time: Optional[dt.datetime] = Field(None, description="Momentul observației la furnizor (UTC). Null dacă nu s-a primit niciodată un preț.", examples=["2026-12-01T14:45:00Z"])
    sync_time: Optional[dt.datetime] = Field(None, description="Momentul în care Collector a acceptat prețul (UTC).", examples=["2026-12-01T15:00:00Z"])
    state: PriceState = Field(description="Valoare derivată: current (până la 16 min), stale (16-20 min), unavailable (peste 20 min, lipsă sau delistat).")
    age_seconds: Optional[int] = Field(None, description="Valoare derivată: secunde între momentul citirii și providerTime. Null dacă providerTime lipsește.", examples=[930])
    unavailable_reason: Optional[UnavailableReason] = Field(None, description="Prezent doar când state este unavailable.")


class StockSummary(CamelModel):
    symbol: str = Field(description="Simbolul bursier, majuscule.", examples=["NVDA"])
    company_name: str = Field(description="Denumirea companiei.", examples=["NVIDIA Corporation"])
    exchange: Exchange = Field(description="Bursa de listare.")
    sector: Optional[str] = Field(None, description="Sectorul. Null dacă furnizorul nu îl clasifică.", examples=["Technology"])
    active: bool = Field(description="False pentru o Acțiune delistată.", examples=[True])
    market_cap: Optional[int] = Field(None, description="Capitalizarea de piață, USD. Null dacă lipsește.", examples=[4580000000000])
    price: PriceSnapshot


class PageInfo(CamelModel):
    limit: int = Field(description="Dimensiunea paginii aplicată.", examples=[20])
    next_cursor: Optional[str] = Field(None, description="Cursor opac pentru pagina următoare. Null la ultima pagină.")
    total_items: int = Field(description="Valoare derivată: numărul de elemente care respectă filtrele.", examples=[4973])


class StockPage(CamelModel):
    items: list[StockSummary]
    page: PageInfo


class StockDetail(CamelModel):
    symbol: str = Field(examples=["NVDA"])
    company_name: str = Field(examples=["NVIDIA Corporation"])
    exchange: Exchange
    sector: Optional[str] = Field(None, examples=["Technology"])
    industry: Optional[str] = Field(None, examples=["Semiconductors"])
    currency: str = Field(description="Moneda de cotare. În v1 întotdeauna USD.", examples=["USD"])
    active: bool = Field(examples=[True])
    listing_date: Optional[dt.date] = Field(None, description="Data listării. Null dacă este necunoscută.", examples=["1999-01-22"])
    market_cap: Optional[int] = Field(None, examples=[4580000000000])
    week52_low: Optional[float] = Field(None, description="Minimul pe 52 de săptămâni, USD. Null dacă lipsește.", examples=[86.62])
    week52_high: Optional[float] = Field(None, description="Maximul pe 52 de săptămâni, USD. Null dacă lipsește.", examples=[212.19])
    avg_volume: Optional[int] = Field(None, description="Volumul mediu zilnic, în acțiuni. Null dacă lipsește.", examples=[180000000])


class PriceResponse(CamelModel):
    symbol: str = Field(examples=["NVDA"])
    currency: str = Field(examples=["USD"])
    price: PriceSnapshot


class HistoryPoint(CamelModel):
    date: dt.date = Field(description="Ziua de tranzacționare. Zilele fără tranzacționare nu au punct.", examples=["2026-11-30"])
    open: float = Field(examples=[182.30])
    high: float = Field(examples=[184.10])
    low: float = Field(examples=[181.60])
    close: float = Field(examples=[182.50])
    volume: int = Field(description="Volumul zilei, în acțiuni.", examples=[171300000])


class PriceHistory(CamelModel):
    symbol: str = Field(examples=["NVDA"])
    currency: str = Field(examples=["USD"])
    range: HistoryRange
    granularity: Granularity
    points: list[HistoryPoint] = Field(description="Ordonate crescător după dată. Listă goală dacă nu există istoric.")
    last_point_date: Optional[dt.date] = Field(None, description="Valoare derivată: data ultimului punct. Null dacă lista este goală.")
    source_synced_at: Optional[dt.datetime] = Field(None, description="Ultima sincronizare reușită a istoricului (UTC). Null dacă nu a existat niciuna.")
    stale: bool = Field(description="True dacă răspunsul vine dintr-o copie mai veche de 10 min, în curs de reîmprospătare.", examples=[False])


class WatchlistItem(CamelModel):
    symbol: str = Field(examples=["AAPL"])
    company_name: str = Field(examples=["Apple Inc."])
    exchange: Exchange
    active: bool = Field(description="False dacă Acțiunea a fost delistată; prețul este atunci unavailable.", examples=[True])
    added_at: dt.datetime = Field(description="Setat de server la adăugare (UTC).", examples=["2026-11-12T08:41:19Z"])
    price: PriceSnapshot


class WatchlistPage(CamelModel):
    items: list[WatchlistItem]
    page: PageInfo


class WatchlistAddRequest(CamelModel):
    """Corp de intrare. Nu conține ownerId sau addedAt: le controlează serverul."""
    model_config = ConfigDict(
        extra="forbid",
        alias_generator=to_camel,
        populate_by_name=True,
        json_schema_extra={"examples": [ex.ADD_REQUEST]},
    )
    symbol: str = Field(pattern=SYMBOL_PATTERN, min_length=1, max_length=7,
                        description="Simbolul Acțiunii de adăugat.", examples=["NVDA"])


# ====================================================================
# 3. Erori: o singură structură JSON
# ====================================================================
class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str,
                 details: Optional[list[dict[str, str]]] = None,
                 headers: Optional[dict[str, str]] = None) -> None:
        self.status, self.code, self.message = status, code, message
        self.details, self.headers = details, headers


def _error_json(request: Request, status: int, code: str, message: str,
                details: Optional[list[dict[str, str]]] = None,
                headers: Optional[dict[str, str]] = None) -> JSONResponse:
    request_id = request.headers.get("x-request-id", "req_unknown")
    body = {"error": {"code": code, "message": message, "details": details, "requestId": request_id}}
    return JSONResponse(status_code=status, content=body, headers=headers)


def not_implemented() -> None:
    """NOT IMPLEMENTED: marchează clar stub-urile."""
    raise ApiError(501, "not_implemented", "Operație neimplementată (stub pentru generarea OpenAPI).")


def _invalid(field: str, issue: str) -> ApiError:
    return ApiError(400, "validation_error", VALIDATION_MESSAGE, [{"field": field, "issue": issue}])


# ====================================================================
# 4. Autentificare: identitate externă (OAuth 2.0 / JWT Bearer)
# ====================================================================
oauth2 = OAuth2AuthorizationCodeBearer(
    authorizationUrl="https://idp.dashboard.example/authorize",  # IdP extern, nu face parte din API
    tokenUrl="https://idp.dashboard.example/token",
    scopes={
        "market:read": "Citește date de piață (Acțiuni, prețuri, istoric).",
        "watchlist:read": "Citește Watchlist-ul propriu.",
        "watchlist:write": "Adaugă sau elimină Acțiuni din Watchlist-ul propriu.",
    },
)


@dataclass
class Principal:
    owner_id: str        # claim-ul `sub` din token: singura sursă pentru proprietar
    scopes: list[str]


def get_principal(security_scopes: SecurityScopes, token: str = Depends(oauth2)) -> Principal:
    """NOT IMPLEMENTED: verifică semnătura JWT, `exp`, `aud`, apoi scopurile cerute.
    Token lipsă, invalid sau expirat -> 401. Scop lipsă -> 403.
    Returnează Principal(owner_id=sub). Proprietarul NU vine niciodată din cerere."""
    not_implemented()
    raise AssertionError("unreachable")


# ====================================================================
# 5. Documentarea răspunsurilor comune
# ====================================================================
def _examples(items: dict[str, Any]) -> dict[str, Any]:
    return {k: {"summary": k, "value": v} for k, v in items.items()}


def _ok(description: str, **examples: Any) -> dict[str, Any]:
    return {"description": description, "content": {"application/json": {"examples": _examples(examples)}}}


def _error(description: str, **examples: Any) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description,
            "content": {"application/json": {"examples": _examples(examples)}}}


_RETRY_AFTER = lambda seconds: {"Retry-After": {  # noqa: E731
    "description": "Secunde de așteptat înainte de reîncercare.",
    "schema": {"type": "integer", "examples": [seconds]}}}

R400 = {400: _error("Date de intrare invalide.", validation=ex.ERR_VALIDATION)}
R401 = {401: _error("Token lipsă, invalid sau expirat.", unauthenticated=ex.ERR_UNAUTH)}
R403 = {403: _error("Tokenul nu are scopul cerut.", forbidden=ex.ERR_FORBIDDEN)}
R404 = {404: _error("Simbol necunoscut în domeniul acceptat.", notFound=ex.ERR_NOT_FOUND)}
R429 = {429: {**_error("Limită de frecvență depășită. Clientul respectă Retry-After.", rateLimited=ex.ERR_RATE),
              "headers": _RETRY_AFTER(2)}}
R503 = {503: {**_error("Stocarea nu poate fi citită sau scrisă, ori rezultatul scrierii nu poate fi confirmat. "
                       "Nu se returnează niciodată zero sau un preț presupus.", unavailable=ex.ERR_UNAVAILABLE),
              "headers": _RETRY_AFTER(1)}}


# ====================================================================
# 6. Aplicația
# ====================================================================
API_DESCRIPTION = """
API HTTP pentru clientul Personal Investment Dashboard.

**Versionare.** Versiunea este în cale (`/api/v1/...`). Schimbări compatibile (rămân în v1): câmpuri noi
în răspuns, parametri opționali noi, endpoint-uri noi. Clientul ignoră câmpurile necunoscute și tratează o
valoare necunoscută de enum ca `unavailable`. Schimbări incompatibile (cale nouă `/api/v2`): eliminarea sau
redenumirea unui câmp, schimbarea tipului sau a sensului, un parametru nou obligatoriu, schimbarea pragurilor
de actualitate. v1 rămâne disponibil pe perioada de depreciere anunțată prin antetele `Deprecation` și `Sunset`.

**Autentificare.** `Authorization: Bearer <JWT>` emis de un furnizor de identitate extern. Proprietarul datelor
private este claim-ul `sub`. API-ul nu are endpoint-uri de înregistrare sau autentificare.

**Paginare.** `limit` și `cursor` opac (maxim 100 pe pagină). `page.nextCursor` este null la ultima pagină.

**Limite de frecvență.** La `429` clientul așteaptă `Retry-After` secunde plus un jitter, apoi reîncearcă,
cel mult 3 ori.

**Actualitatea prețurilor.** `state` este derivat din `providerTime`: `current` (până la 16 min), `stale`
(16-20 min), `unavailable` (peste 20 min, lipsă sau delistat). Prețul lipsă nu este niciodată 0.
"""

app = FastAPI(
    title="Personal Investment Dashboard API",
    version="1.0.0",
    description=API_DESCRIPTION,
    servers=[{"url": "https://api.dashboard.example", "description": "Server de bază (exemplu)"}],
    openapi_tags=[
        {"name": "Market", "description": "Date de piață: Acțiuni, prețuri, istoric. Fără date private."},
        {"name": "Watchlist", "description": "Watchlist-ul privat al utilizatorului autentificat."},
    ],
)


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return _error_json(request, exc.status, exc.code, exc.message, exc.details, exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]) or str(e["loc"][0]), "issue": e["msg"]}
               for e in exc.errors()]
    return _error_json(request, 400, "validation_error", VALIDATION_MESSAGE, details)


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {401: "unauthenticated", 403: "forbidden", 404: "not_found", 429: "rate_limited"}
    return _error_json(request, exc.status_code, codes.get(exc.status_code, "error"),
                       str(exc.detail), None, getattr(exc, "headers", None))


def _check_range(min_v: Optional[float], max_v: Optional[float], name: str) -> None:
    if min_v is not None and max_v is not None and min_v > max_v:
        raise _invalid(f"min{name}", f"nu poate depăși max{name}")


# ====================================================================
# 7. Endpoint-uri: date de piață
# ====================================================================
@app.get(
    "/api/v1/stocks",
    operation_id="listStocks",
    tags=["Market"],
    summary="Consultare piață, Acțiuni în tendințe, filtrare și căutare",
    response_model=StockPage,
    responses={
        200: _ok("Pagină de Acțiuni active.",
                 trendingDefault=ex.PAGE_TRENDING,
                 filteredPage=ex.PAGE_FILTERED,
                 emptyResult=ex.PAGE_EMPTY),
        **R400, **R401, **R403, **R429, **R503,
    },
)
def list_stocks(
    q: Optional[str] = Query(None, min_length=1, max_length=50, examples=["nvid"],
                             description="Căutare după simbol (prefix) sau nume (conține), fără diferență majuscule/minuscule."),
    sort: Optional[SortField] = Query(None, description=(
        "Implicit `trending`, sau `relevance` când `q` este prezent. `trending` = |changePct| descrescător, "
        "doar Acțiuni active cu preț current sau stale și avgVolume >= 100000; egalitate: avgVolume "
        "descrescător, apoi simbol crescător. `relevance` cere `q`.")),
    order: Optional[SortOrder] = Query(None, description=(
        "Implicit `desc` pentru marketCap și changePct, `asc` pentru symbol și name. "
        "Cu `trending` sau `relevance` (ordine fixă) dă 400.")),
    exchange: Optional[Exchange] = Query(None, description="Filtru: bursa."),
    sector: Optional[str] = Query(None, max_length=60, examples=["Technology"],
                                  description="Filtru: sector, potrivire exactă fără diferență majuscule/minuscule."),
    min_market_cap: Optional[int] = Query(None, alias="minMarketCap", ge=0, examples=[1000000000000],
                                          description="Filtru: capitalizare minimă, USD."),
    max_market_cap: Optional[int] = Query(None, alias="maxMarketCap", ge=0,
                                          description="Filtru: capitalizare maximă, USD."),
    min_change_pct: Optional[float] = Query(None, alias="minChangePct", ge=-100, le=1000,
                                            description="Filtru: variație zilnică minimă, %."),
    max_change_pct: Optional[float] = Query(None, alias="maxChangePct", ge=-100, le=1000,
                                            description="Filtru: variație zilnică maximă, %."),
    limit: int = Query(20, ge=1, le=100, description="Dimensiunea paginii. Implicit 20, maxim 100."),
    cursor: Optional[str] = Query(None, max_length=512, description="`page.nextCursor` din răspunsul anterior."),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> StockPage:
    """Un singur endpoint acoperă consultarea generală, tendințele, filtrarea și căutarea, prin parametri.

    Răspunsul nu conține date private și este identic pentru toți utilizatorii. Un rezultat gol este
    `200` cu `items: []`. Un preț `unavailable` este stare de date, nu eroare. Dacă între două cereri
    are loc o sincronizare, granițele paginilor se pot muta: clientul deduplică după `symbol`."""
    _check_range(min_market_cap, max_market_cap, "MarketCap")
    _check_range(min_change_pct, max_change_pct, "ChangePct")
    if order is not None and sort in (SortField.trending, SortField.relevance):
        raise _invalid("order", "nu se aplică pentru sort=trending sau sort=relevance")
    if sort == SortField.relevance and q is None:
        raise _invalid("q", "este obligatoriu pentru sort=relevance")
    not_implemented()  # NOT IMPLEMENTED: citire din Dashboard Database (copii din cache permise)
    raise AssertionError("unreachable")


@app.get(
    "/api/v1/stocks/{symbol}",
    operation_id="getStock",
    tags=["Market"],
    summary="Detaliile unei Acțiuni",
    response_model=StockDetail,
    responses={200: _ok("Date de referință și metrici.", nvda=ex.DETAIL_NVDA),
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def get_stock(
    symbol: str = Path(pattern=SYMBOL_PATTERN, examples=["NVDA"],
                       description="Simbolul Acțiunii (fără diferență majuscule/minuscule)."),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> StockDetail:
    """Returnează și Acțiunile delistate (`active=false`). Prețul se citește separat, de la `/price`."""
    not_implemented()  # NOT IMPLEMENTED
    raise AssertionError("unreachable")


@app.get(
    "/api/v1/stocks/{symbol}/price",
    operation_id="getStockPrice",
    tags=["Market"],
    summary="Cel mai recent preț acceptat",
    response_model=PriceResponse,
    responses={200: _ok("Preț cu stare derivată. Citirea nu cere nimic de la furnizor.",
                        current=ex.PRICE_RESPONSE_CURRENT,
                        unavailableTooOld=ex.PRICE_RESPONSE_UNAVAILABLE),
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def get_stock_price(
    symbol: str = Path(pattern=SYMBOL_PATTERN, examples=["NVDA"]),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> PriceResponse:
    """Citește doar ultimul preț acceptat din stocare. `state=unavailable` (lipsă, delistat sau peste
    20 min) este răspuns `200` cu câmpurile de preț null; defectarea stocării este `503`."""
    not_implemented()  # NOT IMPLEMENTED
    raise AssertionError("unreachable")


@app.get(
    "/api/v1/stocks/{symbol}/history",
    operation_id="getStockHistory",
    tags=["Market"],
    summary="Istoricul zilnic al prețurilor",
    response_model=PriceHistory,
    responses={200: _ok("Puncte zilnice OHLCV. Exemplul este trunchiat la 2 puncte pentru lizibilitate.",
                        nvda1M=ex.HISTORY_NVDA, noHistory=ex.HISTORY_EMPTY),
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def get_stock_history(
    symbol: str = Path(pattern=SYMBOL_PATTERN, examples=["NVDA"]),
    range: HistoryRange = Query(HistoryRange.y1, description="Intervalul cerut. Implicit 1Y, maxim 2Y (retenție 730 de zile)."),
    granularity: Granularity = Query(Granularity.d1, description="Doar `1d` în v1."),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> PriceHistory:
    """Nu este paginat: cel mult circa 504 puncte (2 ani de tranzacționare), ordonate crescător.
    Fără istoric: `200` cu `points: []`."""
    not_implemented()  # NOT IMPLEMENTED
    raise AssertionError("unreachable")


# ====================================================================
# 8. Endpoint-uri: Watchlist privat
# ====================================================================
@app.get(
    "/api/v1/watchlist/items",
    operation_id="listWatchlistItems",
    tags=["Watchlist"],
    summary="Citește Watchlist-ul propriu",
    response_model=WatchlistPage,
    responses={200: _ok("Intrările utilizatorului autentificat, cele mai noi primele.",
                        withDelisted=ex.WATCHLIST_PAGE,
                        symbolNotInWatchlist=ex.WATCHLIST_EMPTY),
               **R400, **R401, **R403, **R429, **R503},
)
def list_watchlist_items(
    symbol: Optional[str] = Query(None, pattern=SYMBOL_PATTERN, examples=["NVDA"],
                                  description="Dacă este prezent, returnează cel mult o intrare (verificare de apartenență)."),
    limit: int = Query(50, ge=1, le=100, description="Implicit 50, maxim 100."),
    cursor: Optional[str] = Query(None, max_length=512, description="`page.nextCursor` din răspunsul anterior."),
    principal: Principal = Security(get_principal, scopes=["watchlist:read"]),
) -> WatchlistPage:
    """Proprietarul este `principal.owner_id` (claim-ul `sub`). Nu există parametru de proprietar.
    Interogarea filtrează întotdeauna după proprietar. Răspunsul nu se pune în cache partajat."""
    not_implemented()  # NOT IMPLEMENTED: citire de la liderul bazei de date
    raise AssertionError("unreachable")


@app.post(
    "/api/v1/watchlist/items",
    operation_id="addWatchlistItem",
    tags=["Watchlist"],
    summary="Adaugă o Acțiune în Watchlist-ul propriu",
    status_code=201,
    response_model=WatchlistItem,
    responses={
        201: _ok("Acțiunea a fost adăugată acum.", added=ex.ADD_RESPONSE),
        200: {"model": WatchlistItem,
              "description": "Acțiunea era deja în Watchlist: fără duplicat și fără eroare (operație idempotentă).",
              "content": {"application/json": {"examples": _examples({"alreadyPresent": ex.ADD_RESPONSE})}}},
        **R400, **R401, **R403, **R404, **R429, **R503,
    },
)
def add_watchlist_item(
    body: WatchlistAddRequest,
    principal: Principal = Security(get_principal, scopes=["watchlist:write"]),
) -> WatchlistItem:
    """Ordine: identitate, validare, permisiune, scriere. Succesul se raportează doar după confirmarea scrierii.
    Câmpurile necunoscute (de exemplu `ownerId`) sunt respinse cu `400`. Dacă confirmarea scrierii se
    pierde, rezultatul este `503`: clientul verifică prin `GET /api/v1/watchlist/items?symbol=...`
    sau reîncearcă (operația este idempotentă)."""
    not_implemented()  # NOT IMPLEMENTED: INSERT idempotent pe (owner_id, stock_id), în liderul bazei de date
    raise AssertionError("unreachable")


@app.delete(
    "/api/v1/watchlist/items/{symbol}",
    operation_id="removeWatchlistItem",
    tags=["Watchlist"],
    summary="Elimină o Acțiune din Watchlist-ul propriu",
    status_code=204,
    response_class=Response,
    responses={204: {"description": "Eliminată sau deja absentă (idempotent). Fără corp."},
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def remove_watchlist_item(
    symbol: str = Path(pattern=SYMBOL_PATTERN, examples=["NVDA"]),
    principal: Principal = Security(get_principal, scopes=["watchlist:write"]),
) -> Response:
    """Simbol necunoscut: `404`. Simbol cunoscut, dar absent din Watchlist: tot `204`."""
    not_implemented()  # NOT IMPLEMENTED: DELETE după (owner_id, stock_id)
    raise AssertionError("unreachable")


# ====================================================================
# 9. Ajustări ale documentului OpenAPI generat
# ====================================================================
def custom_openapi() -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi

    schema = get_openapi(title=app.title, version=app.version, description=app.description,
                         routes=app.routes, servers=app.servers, tags=app.openapi_tags)
    # Intrarea invalidă este 400 cu structura comună, nu 422 cu structura implicită FastAPI.
    for path in schema["paths"].values():
        for operation in path.values():
            operation.get("responses", {}).pop("422", None)
    for name in ("HTTPValidationError", "ValidationError"):
        schema.get("components", {}).get("schemas", {}).pop(name, None)
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi  # type: ignore[method-assign]


# ====================================================================
# 10. Generare: python main.py
# ====================================================================
if __name__ == "__main__":
    import json
    import pathlib

    import yaml

    schema = app.openapi()
    out = pathlib.Path(__file__).parent
    (out / "openapi.json").write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "openapi.yaml").write_text(
        yaml.safe_dump(schema, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
    print("OK:", sorted(schema["paths"]))
