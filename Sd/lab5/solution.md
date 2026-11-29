# Laboratorul 5: Modelează Dashboard-ul și definește-i API-ul — Soluție

Domeniu de aplicare: consultarea pieței, Acțiuni în tendințe, filtrare și căutare, detaliile Acțiunilor, cel mai recent preț acceptat, istoricul zilnic și Watchlist-ul privat (citire, adăugare, eliminare). Comenzile, deținerile, profitul și pierderea, SSE și partajarea publică sunt în afara laboratorului.

Valorile din exemple sunt ilustrative. Momentul de referință al exemplelor este `2026-09-29T14:30:30Z`, imediat după o sincronizare reușită la `14:30:00Z`.

---

## 1. Modelul datelor

### 1.1 Entități

| Entitate | Scop | Identitate |
| --- | --- | --- |
| `stock` | Acțiunea listată din domeniul acceptat (aprox. 5,700) | `stock_id` (intern), unic și după `symbol` |
| `stock_metrics` | Metrici folosite la filtrare și sortare (capitalizare, 52 de săptămâni, volum mediu) | `stock_id` |
| `latest_price` | Cel mai recent preț ACCEPTAT de Collector, un rând per Acțiune | `stock_id` |
| `price_history_point` | Un punct zilnic OHLCV pe zi de tranzacționare | (`stock_id`, `trading_date`) |
| `watchlist_entry` | Apartenența unei Acțiuni la Watchlist-ul unui utilizator | (`owner_id`, `stock_id`) |
| `sync_run` | Înregistrare internă a unei sincronizări de către Market Data Collector | `sync_run_id` |

Utilizatorul este o **identitate externă**: `owner_id` este claim-ul `sub` din token. Nu există tabel local `user` și nici endpoint-uri de autentificare. Există un singur Watchlist per utilizator, deci nu este nevoie de o entitate separată pentru listă.

### 1.2 Câmpurile fiecărei entități

Regula „valoare lipsă": ce înseamnă absența și cum apare în API. Niciun preț lipsă nu devine `0`.

**`stock`**: Acțiunea; relații: are 0..1 `stock_metrics`, 0..1 `latest_price`, 0..N `price_history_point`, 0..N `watchlist_entry`.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Identificator intern stabil, neexpus în API | `2077` | Niciodată |
| `symbol` | Simbol bursier unic, majuscule | `NVDA` | Niciodată |
| `company_name` | Denumirea companiei | `NVIDIA Corporation` | Niciodată |
| `exchange` | Bursa de listare: `NYSE` sau `NASDAQ` | `NASDAQ` | Niciodată |
| `sector` | Sectorul clasificat de furnizor | `Technology` | `null`; excluse de filtrul `sector` |
| `industry` | Industria | `Semiconductors` | `null` |
| `currency` | Moneda de cotare, în v1 doar `USD` | `USD` | Niciodată |
| `active` | `false` pentru o Acțiune delistată | `true` | Niciodată; implicit `true` |
| `listing_date` | Data listării | `1999-01-22` | `null` |

**`stock_metrics`**: metrici reîmprospătate o dată pe zi, odată cu datele de referință; relație: aparține unui `stock` (1:1 opțional).

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Referință către `stock` | `2077` | Niciodată |
| `market_cap` | Capitalizarea de piață, USD, întreg | `4200000000000` | `null`; exclusă din filtrul de capitalizare, ultima la sortare |
| `week52_low` | Minimul pe 52 de săptămâni | `86.62` | `null` |
| `week52_high` | Maximul pe 52 de săptămâni | `212.19` | `null` |
| `avg_volume` | Volumul mediu zilnic, în acțiuni | `180000000` | `null`; Acțiunea nu este eligibilă pentru tendințe |

**`latest_price`**: ultimul preț acceptat; relații: aparține unui `stock` (1:1 opțional) și unui `sync_run` (cel care l-a acceptat).

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Referință către `stock` | `2077` | Niciodată |
| `last_price` | Ultimul preț acceptat, USD | `198.40` | Rândul nu există |
| `change_abs` | Variația zilnică absolută | `6.20` | Rândul nu există |
| `change_pct` | Variația zilnică în procente (`3.23` = 3.23%) | `3.23` | Rândul nu există |
| `provider_time` | Momentul observației la furnizor (UTC), baza regulii de actualitate | `2026-09-29T14:15:00Z` | Rândul nu există |
| `sync_time` | Momentul în care Collector a acceptat prețul (UTC) | `2026-09-29T14:30:00Z` | Rândul nu există |
| `sync_run_id` | Sincronizarea care a acceptat prețul | `8812` | Rândul nu există |

Rândul lipsește dacă niciun preț nu a fost primit vreodată: API-ul răspunde cu starea `unavailable`, motiv `noPriceReceived`. Un rând se înlocuiește doar dacă `provider_time` nou este mai mare decât cel stocat (scriere condiționată), ca o scriere întârziată să nu suprascrie un preț mai nou.

**`price_history_point`**: punct zilnic; relație: aparține unui `stock`; retenție 730 de zile.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Referință către `stock` | `2077` | Niciodată |
| `trading_date` | Ziua de tranzacționare (parte din identitate) | `2026-09-28` | Niciodată |
| `open`, `high`, `low`, `close` | Prețurile zilei, USD | `191.10`, `196.10`, `190.80`, `192.20` | Zi fără punct (weekend, sărbătoare). Niciodată `0` |
| `volume` | Volumul zilei, în acțiuni | `176800000` | Zi fără punct |

**`watchlist_entry`**: relație: aparține unui `stock` și unei identități externe.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `owner_id` | Proprietarul, claim-ul `sub`; niciodată din cerere | `user_7f3a9c` | Niciodată |
| `stock_id` | Acțiunea urmărită | `2077` | Niciodată |
| `added_at` | Momentul adăugării (UTC), setat de server | `2026-09-12T08:41:19Z` | Niciodată |

Perechea (`owner_id`, `stock_id`) este unică: adăugarea repetată nu creează duplicat.

**`sync_run`**: intern, neexpus clienților; scris doar de Market Data Collector.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `sync_run_id` | Identificator | `8812` | Niciodată |
| `kind` | `prices`, `reference` sau `history` | `prices` | Niciodată |
| `started_at` | Începutul sincronizării (UTC) | `2026-09-29T14:30:00Z` | Niciodată |
| `finished_at` | Sfârșitul (UTC) | `2026-09-29T14:30:02Z` | `null` cât timp rulează |
| `outcome` | `accepted`, `rejected` sau `failed` | `accepted` | Niciodată |
| `reason` | Motivul unui `rejected` sau `failed`: `provider_timeout`, `rate_limited`, `invalid_batch`, `storage_error` | `null` | `null` la `accepted` |
| `records_received` | Înregistrări primite de la furnizor | `5700` | `null` dacă nu s-a primit răspuns |
| `records_accepted` | Înregistrări acceptate după validare | `5690` | `null` dacă nu s-a primit răspuns |
| `latest_provider_time` | Cel mai mare `provider_time` din lotul acceptat | `2026-09-29T14:15:00Z` | `null` dacă nu s-a acceptat nimic |

Față de datele din laboratoarele anterioare: `delay_label` nu mai este stocat (este valoare derivată din starea prețului), starea Acțiunii este booleanul `active`, `sector` și `industry` sunt câmpuri separate, iar `latest_price` are în plus `sync_run_id`.

### 1.3 Diagrama ER

```mermaid
erDiagram
    EXTERNAL_IDENTITY ||--o{ WATCHLIST_ENTRY : "owns"
    STOCK ||--o{ WATCHLIST_ENTRY : "is watched in"
    STOCK ||--o| STOCK_METRICS : "has"
    STOCK ||--o| LATEST_PRICE : "has latest accepted"
    STOCK ||--o{ PRICE_HISTORY_POINT : "has daily"
    SYNC_RUN ||--o{ LATEST_PRICE : "accepted in"

    EXTERNAL_IDENTITY {
        string owner_id PK "sub from token, no local table"
    }
    STOCK {
        int stock_id PK
        string symbol UK
        string company_name
        string exchange
        string sector "nullable"
        string industry "nullable"
        string currency
        boolean active
        date listing_date "nullable"
    }
    STOCK_METRICS {
        int stock_id PK, FK
        int market_cap "nullable"
        decimal week52_low "nullable"
        decimal week52_high "nullable"
        int avg_volume "nullable"
    }
    LATEST_PRICE {
        int stock_id PK, FK
        decimal last_price
        decimal change_abs
        decimal change_pct
        datetime provider_time
        datetime sync_time
        int sync_run_id FK
    }
    PRICE_HISTORY_POINT {
        int stock_id PK, FK
        date trading_date PK
        decimal open
        decimal high
        decimal low
        decimal close
        int volume
    }
    WATCHLIST_ENTRY {
        string owner_id PK
        int stock_id PK, FK
        datetime added_at
    }
    SYNC_RUN {
        int sync_run_id PK
        string kind
        datetime started_at
        datetime finished_at "nullable"
        string outcome
        string reason "nullable"
        int records_received "nullable"
        int records_accepted "nullable"
        datetime latest_provider_time "nullable"
    }
```

`EXTERNAL_IDENTITY` este desenată doar pentru a arăta cine deține datele private: nu este tabel local.

### 1.4 Apartenența datelor

| Entitate | Scrie | Citește | Privată |
| --- | --- | --- | --- |
| `stock`, `stock_metrics`, `price_history_point` | Market Data Collector (sincronizare zilnică) | Dashboard Application, copii din cache | Nu |
| `latest_price` | Market Data Collector, singurul care scrie | Dashboard Application, copii din cache | Nu |
| `sync_run` | Market Data Collector | Doar Collector și operatorii | Intern |
| `watchlist_entry` | Dashboard Application, în numele proprietarului | Dashboard Application, doar pentru proprietar | Da: nu intră în cache partajat |

### 1.5 Informații stocate și valori derivate

| Valoare din API | Tip | Cum se obține |
| --- | --- | --- |
| `price.state` | Derivată | Din `ageSeconds` și `active`: `current` până la 960 s (16 min), `stale` între 960 și 1,200 s (20 min), `unavailable` peste 1,200 s, fără rând sau delistat |
| `price.ageSeconds` | Derivată | Momentul citirii minus `provider_time` |
| `price.unavailableReason` | Derivată | `delisted` (din `active`), `tooOld` (din vârstă), `noPriceReceived` (rând absent) |
| Text de afișat (`Întârziat 15 min`, `Învechit`, `Preț indisponibil`) | Derivată, în UI | Din `price.state` |
| `page.totalItems` | Derivată | Numărul de elemente care respectă filtrele |
| `page.nextCursor` | Derivată | Cursor opac construit din ultimul element al paginii |
| Cheia de sortare `trending` | Derivată | `abs(change_pct)` |
| `history.lastPointDate` | Derivată | Maximul `trading_date` din răspuns |
| `history.sourceSyncedAt` | Derivată | `finished_at` al ultimului `sync_run` de tip `history` cu `outcome = accepted` |
| `history.stale` | Derivată | `true` dacă răspunsul vine dintr-o copie mai veche de 10 min |

Conversia numelor: `company_name` -> `companyName`, `market_cap` -> `marketCap`, `week52_low` -> `week52Low`, `avg_volume` -> `avgVolume`, `listing_date` -> `listingDate`, `last_price` -> `lastPrice`, `change_abs` -> `changeAbs`, `change_pct` -> `changePct`, `provider_time` -> `providerTime`, `sync_time` -> `syncTime`, `trading_date` -> `date`, `added_at` -> `addedAt`. `active` rămâne `active`. Marcajele temporale sunt ISO 8601 în UTC. `stock_id`, `owner_id`, `sync_run_id` nu apar în API.

### 1.6 Ordonarea listei de Acțiuni în tendințe

`sort=trending` ordonează după **variația zilnică absolută** `abs(changePct)`, descrescător. Sunt eligibile numai Acțiunile active, cu preț în starea `current` sau `stale` și cu `avgVolume` de cel puțin 100,000 de acțiuni (prag ales ca ipoteză, ca Acțiunile foarte puțin tranzacționate să nu domine lista). Egalitatea se rezolvă după `avgVolume` descrescător, apoi după `symbol` crescător, deci ordinea este deterministă. Acțiunile cu preț `unavailable` nu apar în tendințe, dar apar în celelalte liste.

---

## 2. Endpoint-urile clientului

### 2.1 Inventar

| Acțiunea produsului | Metodă și cale cu versiune | Parametri sau corp | Succes | Regulă de acces |
| --- | --- | --- | --- | --- |
| Consultare generală a pieței | `GET /api/v1/stocks` | `limit`, `cursor` | `200` `StockPage` | Bearer, scop `market:read` |
| Acțiuni în tendințe | `GET /api/v1/stocks` | `sort=trending` (implicit), `limit`, `cursor` | `200` `StockPage` | `market:read` |
| Filtrare | `GET /api/v1/stocks` | `exchange`, `sector`, `minMarketCap`, `maxMarketCap`, `minChangePct`, `maxChangePct`, `sort`, `order` | `200` `StockPage` | `market:read` |
| Căutare după nume sau simbol | `GET /api/v1/stocks` | `q`, `sort=relevance` (implicit cu `q`) | `200` `StockPage` | `market:read` |
| Detaliile unei Acțiuni | `GET /api/v1/stocks/{symbol}` | `symbol` în cale | `200` `StockDetail` | `market:read` |
| Cel mai recent preț acceptat | `GET /api/v1/stocks/{symbol}/price` | `symbol` în cale | `200` `PriceResponse` | `market:read` |
| Istoricul zilnic | `GET /api/v1/stocks/{symbol}/history` | `range`, `granularity` | `200` `PriceHistory` | `market:read` |
| Citirea Watchlist-ului | `GET /api/v1/watchlist/items` | `symbol` (opțional), `limit`, `cursor` | `200` `WatchlistPage` | `watchlist:read`, doar proprietarul din token |
| Adăugarea unei Acțiuni | `POST /api/v1/watchlist/items` | corp `{ "symbol": "NVDA" }` | `201` adăugată, `200` deja prezentă | `watchlist:write`, doar proprietarul din token |
| Eliminarea unei Acțiuni | `DELETE /api/v1/watchlist/items/{symbol}` | `symbol` în cale | `204` | `watchlist:write`, doar proprietarul din token |

Șapte operații pe șase căi. Consultarea pieței, tendințele, filtrarea și căutarea sunt același endpoint, diferențiat prin parametri.

### 2.2 Operațiile

#### `GET /api/v1/stocks`: consultare, tendințe, filtrare, căutare

| Parametru | Obligatoriu | Implicit | Validare |
| --- | --- | --- | --- |
| `q` | Nu | fără | 1-50 de caractere; potrivire cu simbolul (prefix) sau cu numele (conține), fără diferență majuscule/minuscule |
| `sort` | Nu | `trending`; `relevance` când `q` este prezent | `trending`, `relevance` (cere `q`), `symbol`, `name`, `marketCap`, `changePct` |
| `order` | Nu | `desc` pentru `marketCap` și `changePct`, `asc` pentru `symbol` și `name` | `asc` sau `desc`; cu `trending` sau `relevance` dă `400` (ordine fixă) |
| `exchange` | Nu | fără | `NYSE` sau `NASDAQ` |
| `sector` | Nu | fără | până la 60 de caractere, potrivire exactă fără diferență majuscule/minuscule |
| `minMarketCap`, `maxMarketCap` | Nu | fără | întreg `>= 0`; `minMarketCap <= maxMarketCap` |
| `minChangePct`, `maxChangePct` | Nu | fără | număr între -100 și 1000; `min <= max` |
| `limit` | Nu | `20` | întreg între 1 și 100 |
| `cursor` | Nu | prima pagină | valoarea `page.nextCursor` anterioară, până la 512 de caractere |

Lista conține doar Acțiuni active. Fiecare element are un `price` compact cu starea lui. Răspunsul nu conține date private și este identic pentru toți utilizatorii.

Pagină filtrată: `GET /api/v1/stocks?sector=Technology&minMarketCap=1000000000000&limit=2`

```json
{
  "items": [
    {
      "symbol": "NVDA",
      "companyName": "NVIDIA Corporation",
      "exchange": "NASDAQ",
      "sector": "Technology",
      "active": true,
      "marketCap": 4200000000000,
      "price": {
        "lastPrice": 198.4,
        "changeAbs": 6.2,
        "changePct": 3.23,
        "providerTime": "2026-09-29T14:15:00Z",
        "syncTime": "2026-09-29T14:30:00Z",
        "state": "current",
        "ageSeconds": 930,
        "unavailableReason": null
      }
    },
    {
      "symbol": "MSFT",
      "companyName": "Microsoft Corporation",
      "exchange": "NASDAQ",
      "sector": "Technology",
      "active": true,
      "marketCap": 3060000000000,
      "price": {
        "lastPrice": 412.1,
        "changeAbs": -7.7,
        "changePct": -1.83,
        "providerTime": "2026-09-29T14:12:00Z",
        "syncTime": "2026-09-29T14:27:00Z",
        "state": "stale",
        "ageSeconds": 1110,
        "unavailableReason": null
      }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "eyJrIjoxLjgzLCJ2IjoyMTAwMDAwMCwicyI6Ik1TRlQifQ",
    "totalItems": 3
  }
}
```

Rezultat gol: `GET /api/v1/stocks?q=zzzz`

```json
{
  "items": [],
  "page": {
    "limit": 20,
    "nextCursor": null,
    "totalItems": 0
  }
}
```

Tendințe: `GET /api/v1/stocks?limit=3` (implicit `sort=trending`)

```json
{
  "items": [
    {
      "symbol": "NVDA",
      "companyName": "NVIDIA Corporation",
      "exchange": "NASDAQ",
      "sector": "Technology",
      "active": true,
      "marketCap": 4200000000000,
      "price": {
        "lastPrice": 198.4,
        "changeAbs": 6.2,
        "changePct": 3.23,
        "providerTime": "2026-09-29T14:15:00Z",
        "syncTime": "2026-09-29T14:30:00Z",
        "state": "current",
        "ageSeconds": 930,
        "unavailableReason": null
      }
    },
    {
      "symbol": "TSLA",
      "companyName": "Tesla, Inc.",
      "exchange": "NASDAQ",
      "sector": "Consumer Discretionary",
      "active": true,
      "marketCap": 780000000000,
      "price": {
        "lastPrice": 241.3,
        "changeAbs": -7.34,
        "changePct": -2.95,
        "providerTime": "2026-09-29T14:15:00Z",
        "syncTime": "2026-09-29T14:30:00Z",
        "state": "current",
        "ageSeconds": 930,
        "unavailableReason": null
      }
    },
    {
      "symbol": "MSFT",
      "companyName": "Microsoft Corporation",
      "exchange": "NASDAQ",
      "sector": "Technology",
      "active": true,
      "marketCap": 3060000000000,
      "price": {
        "lastPrice": 412.1,
        "changeAbs": -7.7,
        "changePct": -1.83,
        "providerTime": "2026-09-29T14:12:00Z",
        "syncTime": "2026-09-29T14:27:00Z",
        "state": "stale",
        "ageSeconds": 1110,
        "unavailableReason": null
      }
    }
  ],
  "page": {
    "limit": 3,
    "nextCursor": "eyJrIjoxLjgzLCJ2IjoyMTAwMDAwMCwicyI6Ik1TRlQifQ",
    "totalItems": 4973
  }
}
```

#### `GET /api/v1/stocks/{symbol}`: detaliile unei Acțiuni

`symbol`: 1-5 litere, opțional un sufix `.X` sau `-X` (de ex. `BRK.B`), fără diferență majuscule/minuscule. Întoarce și Acțiuni delistate (`active=false`). Simbol necunoscut: `404`.

```json
{
  "symbol": "NVDA",
  "companyName": "NVIDIA Corporation",
  "exchange": "NASDAQ",
  "sector": "Technology",
  "industry": "Semiconductors",
  "currency": "USD",
  "active": true,
  "listingDate": "1999-01-22",
  "marketCap": 4200000000000,
  "week52Low": 86.62,
  "week52High": 212.19,
  "avgVolume": 180000000
}
```

#### `GET /api/v1/stocks/{symbol}/price`: cel mai recent preț acceptat

Citește doar ultimul preț acceptat din stocare: **nu cere o cerere nouă către furnizor**. Un preț `unavailable` (lipsă, delistat sau peste 20 min) este stare de date, deci `200` cu câmpurile de preț `null`. Defectarea stocării este `503`. Prețul lipsă nu este niciodată `0`.

Preț current:

```json
{
  "symbol": "NVDA",
  "currency": "USD",
  "price": {
    "lastPrice": 198.4,
    "changeAbs": 6.2,
    "changePct": 3.23,
    "providerTime": "2026-09-29T14:15:00Z",
    "syncTime": "2026-09-29T14:30:00Z",
    "state": "current",
    "ageSeconds": 930,
    "unavailableReason": null
  }
}
```

Preț indisponibil (furnizor căzut, ultima observație are peste 20 min):

```json
{
  "symbol": "NVDA",
  "currency": "USD",
  "price": {
    "lastPrice": null,
    "changeAbs": null,
    "changePct": null,
    "providerTime": "2026-09-29T14:05:00Z",
    "syncTime": "2026-09-29T14:20:00Z",
    "state": "unavailable",
    "ageSeconds": 1530,
    "unavailableReason": "tooOld"
  }
}
```

#### `GET /api/v1/stocks/{symbol}/history`: istoricul zilnic

| Parametru | Obligatoriu | Implicit | Validare |
| --- | --- | --- | --- |
| `range` | Nu | `1Y` | `1M`, `3M`, `6M`, `1Y`, `2Y` (retenție 730 de zile) |
| `granularity` | Nu | `1d` | doar `1d` în v1 |

Nu este paginat: cel mult aproximativ 504 de puncte (2 ani de tranzacționare), ordonate crescător. Fără istoric: `200` cu `points: []`. Exemplul este trunchiat la 2 puncte, pentru lizibilitate.

```json
{
  "symbol": "NVDA",
  "currency": "USD",
  "range": "1M",
  "granularity": "1d",
  "points": [
    {
      "date": "2026-09-25",
      "open": 189.9,
      "high": 193.5,
      "low": 189.4,
      "close": 190.85,
      "volume": 171300000
    },
    {
      "date": "2026-09-28",
      "open": 191.1,
      "high": 196.1,
      "low": 190.8,
      "close": 192.2,
      "volume": 176800000
    }
  ],
  "lastPointDate": "2026-09-28",
  "sourceSyncedAt": "2026-09-28T20:35:00Z",
  "stale": false
}
```

#### `GET /api/v1/watchlist/items`: citirea Watchlist-ului propriu

| Parametru | Obligatoriu | Implicit | Validare |
| --- | --- | --- | --- |
| `symbol` | Nu | fără | Dacă este prezent, întoarce cel mult o intrare (verificare de apartenență) |
| `limit` | Nu | `50` | întreg între 1 și 100 |
| `cursor` | Nu | prima pagină | `page.nextCursor` anterior |

Cele mai noi intrări primele (`addedAt` descrescător, apoi `symbol`). Nu există parametru de proprietar. Intrările unei Acțiuni delistate rămân, cu `active=false` și preț `unavailable`.

```json
{
  "items": [
    {
      "symbol": "AAPL",
      "companyName": "Apple Inc.",
      "exchange": "NASDAQ",
      "active": true,
      "addedAt": "2026-09-12T08:41:19Z",
      "price": {
        "lastPrice": 230.0,
        "changeAbs": 1.15,
        "changePct": 0.5,
        "providerTime": "2026-09-29T14:15:00Z",
        "syncTime": "2026-09-29T14:30:00Z",
        "state": "current",
        "ageSeconds": 930,
        "unavailableReason": null
      }
    },
    {
      "symbol": "OLDC",
      "companyName": "Old Corp Holdings",
      "exchange": "NYSE",
      "active": false,
      "addedAt": "2026-08-30T17:02:44Z",
      "price": {
        "lastPrice": null,
        "changeAbs": null,
        "changePct": null,
        "providerTime": null,
        "syncTime": null,
        "state": "unavailable",
        "ageSeconds": null,
        "unavailableReason": "delisted"
      }
    }
  ],
  "page": {
    "limit": 50,
    "nextCursor": null,
    "totalItems": 2
  }
}
```

Verificare de apartenență: `GET /api/v1/watchlist/items?symbol=NVDA` când Acțiunea nu este în Watchlist:

```json
{
  "items": [],
  "page": {
    "limit": 50,
    "nextCursor": null,
    "totalItems": 0
  }
}
```

#### `POST /api/v1/watchlist/items`: adăugarea unei Acțiuni

Corp de intrare `WatchlistAddRequest`. Conține doar `symbol` (1-7 caractere, aceeași formă ca mai sus). **Nu conține** `ownerId` sau `addedAt`: le controlează serverul. Orice câmp necunoscut este respins cu `400`.

```json
{
  "symbol": "NVDA"
}
```

`201 Created` când Acțiunea a fost adăugată acum:

```json
{
  "symbol": "NVDA",
  "companyName": "NVIDIA Corporation",
  "exchange": "NASDAQ",
  "active": true,
  "addedAt": "2026-09-29T14:30:50Z",
  "price": {
    "lastPrice": 198.4,
    "changeAbs": 6.2,
    "changePct": 3.23,
    "providerTime": "2026-09-29T14:15:00Z",
    "syncTime": "2026-09-29T14:30:00Z",
    "state": "current",
    "ageSeconds": 950,
    "unavailableReason": null
  }
}
```

`200 OK` (același corp) când Acțiunea era deja în Watchlist: operația este idempotentă, fără duplicat și fără eroare.

Ordinea verificărilor: identitate, validare, permisiune, scriere. Succesul se raportează doar după confirmarea scrierii. Dacă scrierea eșuează sau confirmarea se pierde, răspunsul este `503` și clientul verifică prin `GET /api/v1/watchlist/items?symbol=...` sau reîncearcă, fiind operație idempotentă. Mesajul „nu s-a salvat" nu se afirmă când rezultatul este necunoscut.

#### `DELETE /api/v1/watchlist/items/{symbol}`: eliminarea unei Acțiuni

`204 No Content`, fără corp, când intrarea a fost eliminată sau nu exista (idempotent). Simbol necunoscut în domeniul acceptat: `404`.

### 2.3 Coduri de stare și structura erorilor

| Cod | Când | `error.code` |
| --- | --- | --- |
| `200` | Citire reușită, inclusiv listă goală sau preț `unavailable`; `POST` când Acțiunea era deja prezentă | |
| `201` | `POST`: Acțiune adăugată acum | |
| `204` | `DELETE` reușit | |
| `400` | Date de intrare invalide: parametru în afara limitelor, simbol cu format greșit, combinație invalidă, câmp necunoscut în corp, cursor invalid | `validation_error` |
| `401` | Token lipsă, invalid sau expirat | `unauthenticated` |
| `403` | Token valid, dar fără scopul cerut | `forbidden` |
| `404` | Simbol necunoscut în domeniul acceptat | `stock_not_found` |
| `429` | Limită de frecvență depășită; antet `Retry-After` | `rate_limited` |
| `503` | Stocarea nu poate fi citită sau scrisă, sau rezultatul scrierii nu poate fi confirmat; antet `Retry-After` | `temporarily_unavailable` |

O singură structură pentru toate erorile: `{ "error": { "code", "message", "details", "requestId" } }`. `details` este o listă de `{ "field", "issue" }` sau `null`.

`400`, intrare invalidă (`GET /api/v1/stocks?limit=500`):

```json
{
  "error": {
    "code": "validation_error",
    "message": "Cererea conține valori invalide.",
    "details": [
      {
        "field": "limit",
        "issue": "trebuie să fie între 1 și 100"
      }
    ],
    "requestId": "req_7c1f9a"
  }
}
```

`400`, proprietar trimis în corp (`POST` cu `ownerId`):

```json
{
  "error": {
    "code": "validation_error",
    "message": "Cererea conține valori invalide.",
    "details": [
      {
        "field": "ownerId",
        "issue": "câmp necunoscut: proprietarul se obține din autentificare"
      }
    ],
    "requestId": "req_2b90de"
  }
}
```

`401`:

```json
{
  "error": {
    "code": "unauthenticated",
    "message": "Token lipsă, invalid sau expirat.",
    "details": null,
    "requestId": "req_41aa07"
  }
}
```

`403`:

```json
{
  "error": {
    "code": "forbidden",
    "message": "Tokenul nu are permisiunea watchlist:write.",
    "details": null,
    "requestId": "req_9d03c5"
  }
}
```

`404`:

```json
{
  "error": {
    "code": "stock_not_found",
    "message": "Nu există nicio Acțiune cu simbolul ZZZZ.",
    "details": null,
    "requestId": "req_e5120b"
  }
}
```

`429` (antet `Retry-After: 2`):

```json
{
  "error": {
    "code": "rate_limited",
    "message": "Prea multe cereri. Reîncearcă după Retry-After.",
    "details": null,
    "requestId": "req_0f77a3"
  }
}
```

`503` (antet `Retry-After: 1`):

```json
{
  "error": {
    "code": "temporarily_unavailable",
    "message": "Datele nu pot fi citite acum. Reîncearcă.",
    "details": null,
    "requestId": "req_a6c819"
  }
}
```

### 2.4 Autentificare și acces

- Toate endpoint-urile cer `Authorization: Bearer <JWT>`. Fără token: `401`.
- Scopuri: `market:read` pentru datele de piață, `watchlist:read` și `watchlist:write` pentru Watchlist. Scop lipsă: `403`.
- **Proprietarul vine din autentificare**: `owner_id` este claim-ul `sub`. Nicio cale, niciun parametru și niciun corp nu conțin proprietarul. Un utilizator nu poate indica Watchlist-ul altuia, iar orice `ownerId` trimis în corp este respins cu `400`.
- **Apartenența se verifică la fiecare citire și modificare**: interogările către `watchlist_entry` filtrează întotdeauna după `owner_id` din token, iar scrierea folosește același `owner_id`.
- Datele de piață sunt aceleași pentru orice utilizator autentificat și pot fi servite din copii din cache. Datele din Watchlist sunt private: nu se pun în cache partajat și se citesc de la liderul bazei de date, ca un utilizator să-și vadă propriile scrieri.

### 2.5 Politici comune ale API-ului

**1. Versiunea API-ului.** Versiunea este în cale: `/api/v1/...`.

- Schimbare **compatibilă** (rămâne în v1): un câmp nou în răspuns (de ex. `industry` în `StockSummary`), un parametru opțional nou, un endpoint nou. Clientul ignoră câmpurile necunoscute și tratează o valoare necunoscută de enum ca `unavailable`.
- Schimbare **incompatibilă** (cale nouă `/api/v2/...`): eliminarea sau redenumirea unui câmp (de ex. `lastPrice` devine `price`), schimbarea tipului sau a sensului (de ex. `changePct` din procent în fracție), un parametru nou obligatoriu, schimbarea pragurilor de actualitate. v1 rămâne disponibil pe perioada de depreciere anunțată prin antetele `Deprecation` și `Sunset`.

**2. Mecanismul de autentificare.** OAuth 2.0 cu un furnizor de identitate extern; clientul trimite `Authorization: Bearer <JWT>`. Serverul verifică semnătura, `exp` și `aud`, fără stare locală în instanță, deci orice instanță poate valida orice token. API-ul nu are endpoint-uri de înregistrare, autentificare sau reîmprospătare.

**3. Paginare și limite de frecvență `429`.**

- Paginare: `limit` (implicit 20 la Acțiuni, 50 la Watchlist, maxim 100) și `cursor` opac. Clientul nu construiește și nu interpretează cursorul. `page.nextCursor` este `null` la ultima pagină, iar `page.totalItems` este numărul de elemente care respectă filtrele. Dacă între două cereri are loc o sincronizare, granițele paginilor la `trending` se pot muta: clientul deduplică după `symbol`.
- La `429` clientul așteaptă valoarea din `Retry-After` plus un jitter de 0-500 ms, apoi reîncearcă. Dacă antetul lipsește, începe de la 1 s și dublează de fiecare dată. Cel mult 3 reîncercări. Toate operațiile sunt idempotente, deci sunt sigure la reîncercare. După a treia încercare eșuată, clientul arată eroarea și oferă reîncercarea manuală.

### 2.6 Integrări ale serverului (fără endpoint-uri pentru client)

- **Market Data Collector -> furnizor de date**: cerere HTTPS în lot, periodică (la 60 s pentru prețuri, zilnic pentru date de referință și istoric), cu credențialele păstrate pe server, timeout și respectarea lui `Retry-After`. Clientul nu o declanșează și nu o vede.
- **Market Data Collector -> Dashboard Database**: scrie `latest_price` (condiționat de `provider_time`), `price_history_point`, `stock`, `stock_metrics` și `sync_run`, într-o tranzacție per lot.
- **Dashboard Application -> Dashboard Database și cache**: citește datele acceptate. Copiile din cache nu au endpoint-uri pentru client.
- Nicio citire a clientului nu apelează furnizorul și nu apelează Collector.

---

## 3. OpenAPI generat din codul sursă

Framework: **FastAPI** (Python), într-un singur fișier `main.py`. Definițiile sunt în cod: rute, modele (Pydantic), validare, erori, autentificare (OAuth 2.0 cu scopuri) și exemple. Funcțiile fără logică sunt marcate `NOT IMPLEMENTED` și răspund `501`.

**Dependențe** (`requirements.txt`):

```text
fastapi>=0.110
pydantic>=2.5
pyyaml>=6.0
uvicorn>=0.27
```

**Comanda de generare** (scrie `openapi.yaml` și `openapi.json` lângă `main.py`):

```bash
pip install -r requirements.txt
python main.py
```

Vizualizare locală (opțional): `uvicorn main:app --reload`, apoi `http://127.0.0.1:8000/docs`.

### 3.1 Definițiile din codul sursă (`main.py`)

```python
"""Personal Investment Dashboard - API pentru client, versiunea 1.

Acest fișier conține DOAR definițiile necesare pentru generarea OpenAPI:
rute, modele, validare, erori, autentificare și exemple.
Toate funcțiile marcate cu `NOT IMPLEMENTED` sunt stub-uri: logica reală
(citirea din Dashboard Database, verificarea tokenului) nu face parte din laborator.

Generare OpenAPI:          python main.py        (scrie openapi.yaml și openapi.json)
Rulare locală (opțional):  uvicorn main:app --reload   (documentația la /docs)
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


# ====================================================================
# 0. Exemple JSON (folosite în OpenAPI)
# ====================================================================
# Exemple JSON folosite atât în OpenAPI (main.py), cât și în SOLUTION.md.
#
# Valorile sunt ilustrative. Momentul de referință al exemplelor este
# 2026-09-29T14:30:30Z (marți, zi de tranzacționare), imediat după o
# sincronizare reușită la 14:30:00Z.
#
# Regula de actualitate (ageSeconds = acum - providerTime):
#   până la 960 s (16 min)  -> current
#   între 960 s și 1200 s   -> stale
#   peste 1200 s (20 min)   -> unavailable (tooOld)

# ---------------------------------------------------------------- prețuri
PRICE_NVDA = {
    "lastPrice": 198.40,
    "changeAbs": 6.20,
    "changePct": 3.23,
    "providerTime": "2026-09-29T14:15:00Z",
    "syncTime": "2026-09-29T14:30:00Z",
    "state": "current",
    "ageSeconds": 930,
    "unavailableReason": None,
}
PRICE_TSLA = {
    "lastPrice": 241.30,
    "changeAbs": -7.34,
    "changePct": -2.95,
    "providerTime": "2026-09-29T14:15:00Z",
    "syncTime": "2026-09-29T14:30:00Z",
    "state": "current",
    "ageSeconds": 930,
    "unavailableReason": None,
}
PRICE_MSFT_STALE = {
    "lastPrice": 412.10,
    "changeAbs": -7.70,
    "changePct": -1.83,
    "providerTime": "2026-09-29T14:12:00Z",
    "syncTime": "2026-09-29T14:27:00Z",
    "state": "stale",
    "ageSeconds": 1110,
    "unavailableReason": None,
}
PRICE_AAPL = {
    "lastPrice": 230.00,
    "changeAbs": 1.15,
    "changePct": 0.50,
    "providerTime": "2026-09-29T14:15:00Z",
    "syncTime": "2026-09-29T14:30:00Z",
    "state": "current",
    "ageSeconds": 930,
    "unavailableReason": None,
}
PRICE_DELISTED = {
    "lastPrice": None,
    "changeAbs": None,
    "changePct": None,
    "providerTime": None,
    "syncTime": None,
    "state": "unavailable",
    "ageSeconds": None,
    "unavailableReason": "delisted",
}
PRICE_TOO_OLD = {
    "lastPrice": None,
    "changeAbs": None,
    "changePct": None,
    "providerTime": "2026-09-29T14:05:00Z",
    "syncTime": "2026-09-29T14:20:00Z",
    "state": "unavailable",
    "ageSeconds": 1530,
    "unavailableReason": "tooOld",
}
PRICE_NVDA_AFTER_ADD = dict(PRICE_NVDA, ageSeconds=950)

# ---------------------------------------------------------------- acțiuni
S_NVDA = {
    "symbol": "NVDA", "companyName": "NVIDIA Corporation", "exchange": "NASDAQ",
    "sector": "Technology", "active": True, "marketCap": 4200000000000,
    "price": PRICE_NVDA,
}
S_TSLA = {
    "symbol": "TSLA", "companyName": "Tesla, Inc.", "exchange": "NASDAQ",
    "sector": "Consumer Discretionary", "active": True, "marketCap": 780000000000,
    "price": PRICE_TSLA,
}
S_MSFT = {
    "symbol": "MSFT", "companyName": "Microsoft Corporation", "exchange": "NASDAQ",
    "sector": "Technology", "active": True, "marketCap": 3060000000000,
    "price": PRICE_MSFT_STALE,
}

PAGE_TRENDING = {
    "items": [S_NVDA, S_TSLA, S_MSFT],
    "page": {"limit": 3, "nextCursor": "eyJrIjoxLjgzLCJ2IjoyMTAwMDAwMCwicyI6Ik1TRlQifQ", "totalItems": 4973},
}
PAGE_FILTERED = {
    "items": [S_NVDA, S_MSFT],
    "page": {"limit": 2, "nextCursor": "eyJrIjoxLjgzLCJ2IjoyMTAwMDAwMCwicyI6Ik1TRlQifQ", "totalItems": 3},
}
PAGE_EMPTY = {
    "items": [],
    "page": {"limit": 20, "nextCursor": None, "totalItems": 0},
}

DETAIL_NVDA = {
    "symbol": "NVDA", "companyName": "NVIDIA Corporation", "exchange": "NASDAQ",
    "sector": "Technology", "industry": "Semiconductors", "currency": "USD",
    "active": True, "listingDate": "1999-01-22", "marketCap": 4200000000000,
    "week52Low": 86.62, "week52High": 212.19, "avgVolume": 180000000,
}

PRICE_RESPONSE_CURRENT = {"symbol": "NVDA", "currency": "USD", "price": PRICE_NVDA}
PRICE_RESPONSE_UNAVAILABLE = {"symbol": "NVDA", "currency": "USD", "price": PRICE_TOO_OLD}

HISTORY_NVDA = {
    "symbol": "NVDA", "currency": "USD", "range": "1M", "granularity": "1d",
    "points": [
        {"date": "2026-09-25", "open": 189.90, "high": 193.50, "low": 189.40, "close": 190.85, "volume": 171300000},
        {"date": "2026-09-28", "open": 191.10, "high": 196.10, "low": 190.80, "close": 192.20, "volume": 176800000},
    ],
    "lastPointDate": "2026-09-28",
    "sourceSyncedAt": "2026-09-28T20:35:00Z",
    "stale": False,
}

W_AAPL = {
    "symbol": "AAPL", "companyName": "Apple Inc.", "exchange": "NASDAQ",
    "active": True, "addedAt": "2026-09-12T08:41:19Z", "price": PRICE_AAPL,
}
W_OLDC = {
    "symbol": "OLDC", "companyName": "Old Corp Holdings", "exchange": "NYSE",
    "active": False, "addedAt": "2026-08-30T17:02:44Z", "price": PRICE_DELISTED,
}
WATCHLIST_PAGE = {
    "items": [W_AAPL, W_OLDC],
    "page": {"limit": 50, "nextCursor": None, "totalItems": 2},
}
WATCHLIST_EXISTS_CHECK = {
    "items": [],
    "page": {"limit": 50, "nextCursor": None, "totalItems": 0},
}
ADD_REQUEST = {"symbol": "NVDA"}
ADD_RESPONSE = {
    "symbol": "NVDA", "companyName": "NVIDIA Corporation", "exchange": "NASDAQ",
    "active": True, "addedAt": "2026-09-29T14:30:50Z", "price": PRICE_NVDA_AFTER_ADD,
}

# ---------------------------------------------------------------- erori
def _err(code, message, details=None, request_id="req_7c1f9a"):
    return {"error": {"code": code, "message": message, "details": details, "requestId": request_id}}

ERR_VALIDATION = _err(
    "validation_error", "Cererea conține valori invalide.",
    [{"field": "limit", "issue": "trebuie să fie între 1 și 100"}],
)
ERR_VALIDATION_BODY = _err(
    "validation_error", "Cererea conține valori invalide.",
    [{"field": "ownerId", "issue": "câmp necunoscut: proprietarul se obține din autentificare"}],
    "req_2b90de",
)
ERR_UNAUTH = _err("unauthenticated", "Token lipsă, invalid sau expirat.", None, "req_41aa07")
ERR_FORBIDDEN = _err("forbidden", "Tokenul nu are permisiunea watchlist:write.", None, "req_9d03c5")
ERR_NOT_FOUND = _err("stock_not_found", "Nu există nicio Acțiune cu simbolul ZZZZ.", None, "req_e5120b")
ERR_RATE = _err("rate_limited", "Prea multe cereri. Reîncearcă după Retry-After.", None, "req_0f77a3")
ERR_UNAVAILABLE = _err(
    "temporarily_unavailable", "Datele nu pot fi citite acum. Reîncearcă.", None, "req_a6c819",
)


# ====================================================================
# 1. Constante și enumerări
# ====================================================================
SYMBOL_PATTERN = r"^[A-Za-z]{1,5}([.-][A-Za-z])?$"  # ex. NVDA, BRK.B


class Exchange(str, Enum):
    NYSE = "NYSE"
    NASDAQ = "NASDAQ"


class PriceState(str, Enum):
    """Stare DERIVATĂ (nu este stocată), calculată din providerTime la fiecare citire."""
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
        examples=["validation_error"],
    )
    message: str = Field(description="Mesaj pentru dezvoltator, nu pentru afișare directă.")
    details: Optional[list[ErrorDetail]] = Field(None, description="Detalii pe câmp. Null când nu există.")
    request_id: str = Field(description="Identificator pentru depanare.", examples=["req_7c1f9a"])


class ErrorResponse(CamelModel):
    """Singura structură de eroare a API-ului."""
    error: ErrorBody


class PriceSnapshot(CamelModel):
    """Cel mai recent preț ACCEPTAT de Collector, plus starea derivată."""
    last_price: Optional[float] = Field(None, description="Ultimul preț acceptat, în USD. Null când starea este unavailable. Niciodată 0 pentru lipsă.", examples=[198.40])
    change_abs: Optional[float] = Field(None, description="Variația zilnică absolută. Null când starea este unavailable.", examples=[6.20])
    change_pct: Optional[float] = Field(None, description="Variația zilnică în procente (3.23 înseamnă 3.23%). Null când starea este unavailable.", examples=[3.23])
    provider_time: Optional[dt.datetime] = Field(None, description="Momentul observației la furnizor (UTC). Null dacă nu s-a primit niciodată un preț.", examples=["2026-09-29T14:15:00Z"])
    sync_time: Optional[dt.datetime] = Field(None, description="Momentul în care Collector a acceptat prețul (UTC).", examples=["2026-09-29T14:30:00Z"])
    state: PriceState = Field(description="Valoare derivată: current (până la 16 min), stale (16-20 min), unavailable (peste 20 min, lipsă sau delistat).")
    age_seconds: Optional[int] = Field(None, description="Valoare derivată: secunde între acum și providerTime. Null dacă providerTime lipsește.", examples=[930])
    unavailable_reason: Optional[UnavailableReason] = Field(None, description="Prezent doar când state este unavailable.")


class StockSummary(CamelModel):
    symbol: str = Field(description="Simbolul bursier, majuscule.", examples=["NVDA"])
    company_name: str = Field(description="Denumirea companiei.", examples=["NVIDIA Corporation"])
    exchange: Exchange = Field(description="Bursa de listare.")
    sector: Optional[str] = Field(None, description="Sectorul. Null dacă furnizorul nu îl clasifică.", examples=["Technology"])
    active: bool = Field(description="False pentru Acțiuni delistate.", examples=[True])
    market_cap: Optional[int] = Field(None, description="Capitalizarea de piață în USD. Null dacă lipsește.", examples=[4200000000000])
    price: PriceSnapshot


class PageInfo(CamelModel):
    limit: int = Field(description="Dimensiunea paginii aplicată.", examples=[20])
    next_cursor: Optional[str] = Field(None, description="Cursor opac pentru pagina următoare. Null la ultima pagină.")
    total_items: int = Field(description="Valoare derivată: numărul total de elemente care respectă filtrele.", examples=[4973])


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
    market_cap: Optional[int] = Field(None, examples=[4200000000000])
    week52_low: Optional[float] = Field(None, description="Minimul pe 52 de săptămâni. Null dacă lipsește.", examples=[86.62])
    week52_high: Optional[float] = Field(None, description="Maximul pe 52 de săptămâni. Null dacă lipsește.", examples=[212.19])
    avg_volume: Optional[int] = Field(None, description="Volumul mediu zilnic, în acțiuni. Null dacă lipsește.", examples=[180000000])


class PriceResponse(CamelModel):
    symbol: str = Field(examples=["NVDA"])
    currency: str = Field(examples=["USD"])
    price: PriceSnapshot


class HistoryPoint(CamelModel):
    date: dt.date = Field(description="Ziua de tranzacționare. Zilele fără tranzacționare nu au punct.", examples=["2026-09-28"])
    open: float = Field(examples=[191.10])
    high: float = Field(examples=[196.10])
    low: float = Field(examples=[190.80])
    close: float = Field(examples=[192.20])
    volume: int = Field(examples=[176800000])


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
    added_at: dt.datetime = Field(description="Setat de server la adăugare (UTC).", examples=["2026-09-12T08:41:19Z"])
    price: PriceSnapshot


class WatchlistPage(CamelModel):
    items: list[WatchlistItem]
    page: PageInfo


class WatchlistAddRequest(CamelModel):
    """Corp de intrare. Nu conține ownerId sau addedAt: le controlează serverul."""
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [ADD_REQUEST]},
    )
    symbol: str = Field(pattern=SYMBOL_PATTERN, min_length=1, max_length=7, description="Simbolul Acțiunii de adăugat.", examples=["NVDA"])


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
    rid = request.headers.get("x-request-id", "req_unknown")
    body = {"error": {"code": code, "message": message, "details": details, "requestId": rid}}
    return JSONResponse(status_code=status, content=body, headers=headers)


def not_implemented() -> None:
    """NOT IMPLEMENTED: marchează clar stub-urile."""
    raise ApiError(501, "not_implemented", "Operație neimplementată (stub pentru generarea OpenAPI).")


# ====================================================================
# 4. Autentificare: identitate externă (OAuth 2.0 / JWT Bearer)
# ====================================================================
oauth2 = OAuth2AuthorizationCodeBearer(
    authorizationUrl="https://idp.dashboard.example/authorize",   # IdP extern, nu face parte din API
    tokenUrl="https://idp.dashboard.example/token",
    scopes={
        "market:read": "Citește date de piață (Acțiuni, prețuri, istoric).",
        "watchlist:read": "Citește Watchlist-ul propriu.",
        "watchlist:write": "Adaugă sau elimină Acțiuni din Watchlist-ul propriu.",
    },
)


@dataclass
class Principal:
    owner_id: str            # claim `sub` din token. Singura sursă pentru proprietar.
    scopes: list[str]


def get_principal(security_scopes: SecurityScopes, token: str = Depends(oauth2)) -> Principal:
    """NOT IMPLEMENTED: verifică semnătura JWT, `exp`, `aud`, apoi scopurile cerute.
    Token lipsă/invalid/expirat -> 401. Scop lipsă -> 403.
    Returnează Principal(owner_id=sub). Proprietarul NU vine niciodată din cerere."""
    not_implemented()
    raise AssertionError("unreachable")


# ====================================================================
# 5. Documentarea răspunsurilor comune
# ====================================================================
def _resp(description: str, **examples: Any) -> dict[str, Any]:
    return {
        "model": ErrorResponse,
        "description": description,
        "content": {"application/json": {"examples": {
            k: {"summary": k, "value": v} for k, v in examples.items()}}},
    }


R400 = {400: _resp("Date de intrare invalide.", validation=ERR_VALIDATION)}
R401 = {401: _resp("Token lipsă, invalid sau expirat.", unauthenticated=ERR_UNAUTH)}
R403 = {403: _resp("Tokenul nu are scopul cerut.", forbidden=ERR_FORBIDDEN)}
R404 = {404: _resp("Simbol necunoscut.", notFound=ERR_NOT_FOUND)}
R429 = {429: {
    **_resp("Limită de frecvență depășită. Clientul respectă Retry-After.", rateLimited=ERR_RATE),
    "headers": {"Retry-After": {"description": "Secunde de așteptat înainte de reîncercare.",
                                "schema": {"type": "integer", "examples": [2]}}},
}}
R503 = {503: {
    **_resp("Datele nu pot fi citite acum (stocare sau limita de rezervă). Nu se returnează zero sau preț presupus.",
            unavailable=ERR_UNAVAILABLE),
    "headers": {"Retry-After": {"description": "Secunde de așteptat înainte de reîncercare.",
                                "schema": {"type": "integer", "examples": [1]}}},
}}


def _ok(description: str, **examples: Any) -> dict[str, Any]:
    return {"description": description, "content": {"application/json": {"examples": {
        k: {"summary": k, "value": v} for k, v in examples.items()}}}}


# ====================================================================
# 6. Aplicația
# ====================================================================
API_DESCRIPTION = """
API HTTP pentru clientul Personal Investment Dashboard.

**Versionare.** Versiunea este în cale (`/api/v1/...`). Schimbări compatibile (rămân în v1):
câmpuri noi în răspuns, parametri opționali noi, endpoint-uri noi. Clientul ignoră câmpurile
necunoscute și tratează o valoare necunoscută de enum ca `unavailable`.
Schimbări incompatibile (cale nouă `/api/v2`): eliminarea sau redenumirea unui câmp, schimbarea
tipului sau a sensului, un parametru nou obligatoriu, schimbarea pragurilor de actualitate.
v1 rămâne disponibil pe perioada de depreciere anunțată prin antetele `Deprecation` și `Sunset`.

**Autentificare.** `Authorization: Bearer <JWT>` emis de un furnizor de identitate extern.
Proprietarul datelor private este claim-ul `sub`. API-ul nu are endpoint-uri de autentificare.

**Paginare.** `limit` (implicit 20, maxim 100) și `cursor` opac. `page.nextCursor` este null la ultima pagină.

**Limite de frecvență.** La `429` clientul așteaptă `Retry-After` secunde, apoi reîncearcă
cu backoff exponențial și jitter, cel mult 3 încercări.

**Actualitatea prețurilor.** `state` este derivat din `providerTime`: `current` (până la 16 min),
`stale` (16-20 min), `unavailable` (peste 20 min, lipsă sau delistat). Prețul lipsă nu este niciodată 0.
"""

app = FastAPI(
    title="Personal Investment Dashboard API",
    version="1.0.0",
    description=API_DESCRIPTION,
    servers=[{"url": "https://api.dashboard.example", "description": "Server de bază (exemplu)"}],
    openapi_tags=[
        {"name": "Market", "description": "Date de piață: Acțiuni, prețuri, istoric. Răspunsuri fără date private."},
        {"name": "Watchlist", "description": "Watchlist privat al utilizatorului autentificat."},
    ],
)


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return _error_json(request, exc.status, exc.code, exc.message, exc.details, exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {"field": ".".join(str(p) for p in e["loc"][1:]) or str(e["loc"][0]), "issue": e["msg"]}
        for e in exc.errors()
    ]
    return _error_json(request, 400, "validation_error", "Cererea conține valori invalide.", details)


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {401: "unauthenticated", 403: "forbidden", 404: "not_found", 429: "rate_limited"}
    return _error_json(request, exc.status_code, codes.get(exc.status_code, "error"),
                       str(exc.detail), None, getattr(exc, "headers", None))


def _check_ranges(min_v: Optional[float], max_v: Optional[float], name: str) -> None:
    if min_v is not None and max_v is not None and min_v > max_v:
        raise ApiError(400, "validation_error", "Cererea conține valori invalide.",
                       [{"field": f"min{name}", "issue": f"nu poate depăși max{name}"}])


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
                 trendingDefault=PAGE_TRENDING,
                 filteredPage=PAGE_FILTERED,
                 emptyResult=PAGE_EMPTY),
        **R400, **R401, **R403, **R429, **R503,
    },
)
def list_stocks(
    q: Optional[str] = Query(None, min_length=1, max_length=50,
                             description="Căutare după simbol (prefix) sau nume (conține), fără diferență majuscule/minuscule.",
                             examples=["nvid"]),
    sort: Optional[SortField] = Query(None,
                                      description="Implicit `trending` (sau `relevance` când `q` este prezent). "
                                                  "`trending` = |changePct| descrescător, doar Acțiuni active cu preț current/stale și avgVolume >= 100000; "
                                                  "egalitate: avgVolume descrescător, apoi simbol crescător. `relevance` cere `q`."),
    order: Optional[SortOrder] = Query(None,
                                       description="Implicit `desc` pentru marketCap și changePct, `asc` pentru symbol și name. "
                                                   "Nu se combină cu `trending` sau `relevance` (ordine fixă): 400."),
    exchange: Optional[Exchange] = Query(None, description="Filtru: bursa."),
    sector: Optional[str] = Query(None, max_length=60, description="Filtru: sector, potrivire exactă fără diferență majuscule/minuscule.", examples=["Technology"]),
    min_market_cap: Optional[int] = Query(None, alias="minMarketCap", ge=0, description="Filtru: capitalizare minimă (USD).", examples=[1000000000000]),
    max_market_cap: Optional[int] = Query(None, alias="maxMarketCap", ge=0, description="Filtru: capitalizare maximă (USD)."),
    min_change_pct: Optional[float] = Query(None, alias="minChangePct", ge=-100, le=1000, description="Filtru: variație zilnică minimă (%)."),
    max_change_pct: Optional[float] = Query(None, alias="maxChangePct", ge=-100, le=1000, description="Filtru: variație zilnică maximă (%)."),
    limit: int = Query(20, ge=1, le=100, description="Dimensiunea paginii. Implicit 20, maxim 100."),
    cursor: Optional[str] = Query(None, max_length=512, description="`page.nextCursor` din răspunsul anterior."),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> StockPage:
    """Un singur endpoint acoperă consultarea generală, tendințele, filtrarea și căutarea, prin parametri.

    Răspunsul nu conține date private și este identic pentru toți utilizatorii.
    Un rezultat gol este `200` cu `items: []`. Un preț `unavailable` este stare de date, nu eroare.
    Granițele paginilor pot să se mute dacă între cereri are loc o sincronizare: clientul deduplică după `symbol`."""
    _check_ranges(min_market_cap, max_market_cap, "MarketCap")
    _check_ranges(min_change_pct, max_change_pct, "ChangePct")
    if order is not None and sort in (SortField.trending, SortField.relevance):
        raise ApiError(400, "validation_error", "Cererea conține valori invalide.",
                       [{"field": "order", "issue": "nu se aplică pentru sort=trending sau sort=relevance"}])
    if sort == SortField.relevance and q is None:
        raise ApiError(400, "validation_error", "Cererea conține valori invalide.",
                       [{"field": "q", "issue": "este obligatoriu pentru sort=relevance"}])
    not_implemented()  # NOT IMPLEMENTED: citire din Dashboard Database (copii din cache permise)
    raise AssertionError("unreachable")


@app.get(
    "/api/v1/stocks/{symbol}",
    operation_id="getStock",
    tags=["Market"],
    summary="Detaliile unei Acțiuni",
    response_model=StockDetail,
    responses={200: _ok("Date de referință și metrici.", nvda=DETAIL_NVDA),
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def get_stock(
    symbol: str = Path(pattern=SYMBOL_PATTERN, description="Simbolul Acțiunii (fără diferență majuscule/minuscule).", examples=["NVDA"]),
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
    responses={200: _ok("Preț cu stare derivată. Citirea nu cere o cerere nouă către furnizor.",
                        current=PRICE_RESPONSE_CURRENT,
                        unavailableTooOld=PRICE_RESPONSE_UNAVAILABLE),
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def get_stock_price(
    symbol: str = Path(pattern=SYMBOL_PATTERN, examples=["NVDA"]),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> PriceResponse:
    """Citește doar ultimul preț acceptat din stocare. `state=unavailable` (lipsă, delistat sau peste 20 min)
    este răspuns `200` cu câmpurile de preț null; defectarea stocării este `503`."""
    not_implemented()  # NOT IMPLEMENTED
    raise AssertionError("unreachable")


@app.get(
    "/api/v1/stocks/{symbol}/history",
    operation_id="getStockHistory",
    tags=["Market"],
    summary="Istoricul zilnic al prețurilor",
    response_model=PriceHistory,
    responses={200: _ok("Puncte zilnice OHLCV. Exemplul este trunchiat la 2 puncte pentru lizibilitate.",
                        nvda1M=HISTORY_NVDA),
               **R400, **R401, **R403, **R404, **R429, **R503},
)
def get_stock_history(
    symbol: str = Path(pattern=SYMBOL_PATTERN, examples=["NVDA"]),
    range: HistoryRange = Query(HistoryRange.y1, description="Intervalul cerut. Implicit 1Y, maxim 2Y (retenție 730 de zile)."),
    granularity: Granularity = Query(Granularity.d1, description="Doar `1d` în v1."),
    principal: Principal = Security(get_principal, scopes=["market:read"]),
) -> PriceHistory:
    """Nu este paginat: cel mult aproximativ 504 puncte (2 ani de tranzacționare).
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
                        withDelisted=WATCHLIST_PAGE,
                        symbolNotInWatchlist=WATCHLIST_EXISTS_CHECK),
               **R400, **R401, **R403, **R429, **R503},
)
def list_watchlist_items(
    symbol: Optional[str] = Query(None, pattern=SYMBOL_PATTERN, description="Dacă este prezent, returnează cel mult o intrare (verificare de apartenență).", examples=["NVDA"]),
    limit: int = Query(50, ge=1, le=100, description="Implicit 50, maxim 100."),
    cursor: Optional[str] = Query(None, max_length=512),
    principal: Principal = Security(get_principal, scopes=["watchlist:read"]),
) -> WatchlistPage:
    """Proprietarul este `principal.owner_id` (claim `sub`). Nu există parametru de proprietar.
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
        201: _ok("Acțiunea a fost adăugată acum.", added=ADD_RESPONSE),
        200: {"model": WatchlistItem, "description": "Acțiunea era deja în Watchlist. Fără duplicat, fără eroare (operație idempotentă).",
              "content": {"application/json": {"examples": {"alreadyPresent": {"summary": "alreadyPresent", "value": ADD_RESPONSE}}}}},
        **R400, **R401, **R403, **R404, **R429, **R503,
    },
)
def add_watchlist_item(
    body: WatchlistAddRequest,
    principal: Principal = Security(get_principal, scopes=["watchlist:write"]),
) -> WatchlistItem:
    """Ordine: identitate, validare, permisiune, scriere. Succesul se raportează doar după commit confirmat.
    Câmpuri necunoscute (de ex. `ownerId`) sunt respinse cu `400`.
    Dacă confirmarea scrierii se pierde, rezultatul este `503`: clientul verifică prin
    `GET /api/v1/watchlist/items?symbol=...` sau reîncearcă (idempotent)."""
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
    """Simbol necunoscut: `404`. Simbol cunoscut dar absent din Watchlist: tot `204`."""
    not_implemented()  # NOT IMPLEMENTED: DELETE după (owner_id, stock_id)
    raise AssertionError("unreachable")


# ====================================================================
# 9. Ajustări ale documentului OpenAPI generat
# ====================================================================
def custom_openapi() -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi

    schema = get_openapi(
        title=app.title, version=app.version, description=app.description,
        routes=app.routes, servers=app.servers, tags=app.openapi_tags,
    )
    # Eroarea de intrare este 400 cu structura comună, nu 422 cu structura implicită FastAPI.
    for path in schema["paths"].values():
        for op in path.values():
            op.get("responses", {}).pop("422", None)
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
```

### 3.2 Ce a fost verificat

- Documentul generat este valid OpenAPI 3.1.0 (verificat cu `openapi-spec-validator`).
- Cele 7 operații și 6 căi din document coincid cu inventarul din secțiunea 2.1.
- Parametrii sunt în `camelCase` (`minMarketCap`, `minChangePct`), modelele de răspuns la fel; `active` rămâne `active`.
- Eroarea de intrare este `400` cu structura comună. Răspunsul implicit `422` al FastAPI și schemele lui au fost eliminate din document.
- Exemple prezente în document: pagină filtrată, listă goală și pagină de tendințe la `GET /api/v1/stocks`, preț current și preț indisponibil la `/price`, istoric, Watchlist (cu Acțiune delistată și verificare de apartenență), `201` și `200` la `POST`, plus un exemplu de eroare pentru fiecare cod `400`, `401`, `403`, `404`, `429`, `503`.
- Stub-urile au fost apelate cu un client de test: fără token dă `401`; `limit=500`, `minMarketCap` mai mare decât `maxMarketCap`, `order` cu `sort=trending`, simbol invalid, `range=5Y` și `ownerId` în corp dau `400` cu structura comună; un corp valid ajunge la stub (`501`).

### 3.3 Verificarea în instrumentul de vizualizare (de făcut de student)

Documentul nu a fost deschis într-un instrument grafic. Pentru predare: rulează `python main.py`, deschide `https://editor.swagger.io/`, importă `openapi.yaml` (File, Import file), compară fiecare dintre cele 7 operații cu inventarul din secțiunea 2.1, verifică exemplele (pagina filtrată, lista goală, o eroare) și adaugă o captură de ecran sau o scurtă înregistrare.

---

## 4. Flux al clientului

```text
Open trending Stocks -> open one Stock for more market data -> add it to Watchlist
```

**Setări comune:** URL de bază `https://api.dashboard.example`, toate căile încep cu `/api/v1`. Fiecare cerere poartă `Authorization: Bearer <access token>` obținut de la furnizorul de identitate extern, cu scopurile `market:read watchlist:read watchlist:write`. Momentul exemplelor: `2026-09-29T14:30:30Z`.

### 4.1 Endpoint-urile în ordinea apelurilor

| Pas | Apel | Răspuns |
| --- | --- | --- |
| 1 | `GET /api/v1/stocks?limit=3` | `200`, exemplul „Tendințe": NVDA, TSLA, MSFT, `totalItems` 4973 |
| 2a | `GET /api/v1/stocks/NVDA` | `200`, exemplul `StockDetail` |
| 2b | `GET /api/v1/stocks/NVDA/price` | `200`, preț `current`, `ageSeconds` 930 |
| 2c | `GET /api/v1/stocks/NVDA/history?range=1M` | `200`, exemplul `PriceHistory` |
| 2d | `GET /api/v1/watchlist/items?symbol=NVDA` | `200`, `items: []` (nu este încă în Watchlist) |
| 3 | `POST /api/v1/watchlist/items` cu corpul `{ "symbol": "NVDA" }` | `201`, exemplul „adăugată" |

Pașii 2a-2d pornesc în paralel la deschiderea ecranului cu detaliile. Cererile de date de piață pentru acest ecran sunt 2a, 2b și 2c; cererea 2d decide dacă butonul arată „Adaugă" sau „În Watchlist".

Exemplu complet pentru pasul 1:

```http
GET /api/v1/stocks?limit=3 HTTP/1.1
Host: api.dashboard.example
Authorization: Bearer eyJhbGciOi...
Accept: application/json
```

Exemplu complet pentru pasul 3:

```http
POST /api/v1/watchlist/items HTTP/1.1
Host: api.dashboard.example
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json

{ "symbol": "NVDA" }
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
```

Corpul răspunsului este exemplul `201` de la `POST /api/v1/watchlist/items` din secțiunea 2.2.

### 4.2 Ce afișează UI-ul

**Ecranul cu Acțiuni în tendințe (pasul 1)**

| Situație | Ce afișează UI-ul |
| --- | --- |
| La încărcare | Rânduri schelet (skeleton), fără valori |
| Succes | Un rând per Acțiune: simbol, denumire, preț, variație colorată după semn, eticheta stării prețului (`current`: „Întârziat 15 min", `stale`: „Învechit", `unavailable`: „Preț indisponibil", fără număr) |
| Listă goală | „Nicio Acțiune găsită" și butonul „Resetează filtrele" |
| Cerere eșuată | `401`: trimitere la autentificare. `429`: așteaptă `Retry-After` și reîncearcă automat (cel mult 3 ori), cu mesaj discret „Se reîncearcă…". `503` sau rețea căzută: banner „Datele nu pot fi încărcate acum" și buton „Reîncearcă"; dacă exista o listă anterioară, rămâne afișată |

**Ecranul cu detaliile unei Acțiuni (pașii 2a-2d)**

Secțiunile se încarcă independent: o secțiune eșuată nu blochează celelalte.

| Secțiune | La încărcare | Succes | Gol | Eroare |
| --- | --- | --- | --- | --- |
| Antet (2a) | Schelet | Simbol, denumire, bursă, sector, capitalizare, minim și maxim pe 52 de săptămâni | Câmpurile `null` se afișează ca „-" | `404`: „Acțiune necunoscută" și revenire la listă. Altfel „Reîncearcă" |
| Preț (2b) | Schelet | Preț, variație și ora furnizorului, cu eticheta stării | `unavailable`: „Preț indisponibil" și ora ultimei observații dacă există. Niciodată 0 | `503`: „Prețul nu poate fi citit acum" și „Reîncearcă" |
| Istoric (2c) | Schelet al graficului | Grafic zilnic. `stale: true` adaugă „Se actualizează…" | `points: []`: „Nu există istoric" | „Graficul nu poate fi încărcat" și „Reîncearcă", fără a afecta prețul |
| Buton Watchlist (2d) | Dezactivat | `items` nevid: „În Watchlist". Gol: „Adaugă în Watchlist" | | Buton dezactivat cu „Nu se poate verifica", reîncercare automată |

**Adăugarea în Watchlist (pasul 3)**

| Situație | Ce afișează UI-ul |
| --- | --- |
| La încărcare | Buton dezactivat cu indicator, ca să nu se trimită de două ori |
| Succes (`201` sau `200`) | „În Watchlist"; la `200` fără mesaj de eroare, Acțiunea era deja acolo |
| Listă goală | Nu se aplică |
| Cerere eșuată | `400` sau `404`: mesaj lângă buton și butonul rămâne „Adaugă". `401`: autentificare și apoi reîncercare. `429`: așteaptă `Retry-After` și reîncearcă. `503` sau expirarea timpului: „Nu am putut confirma salvarea" cu două acțiuni, „Verifică" (`GET /api/v1/watchlist/items?symbol=NVDA`) și „Reîncearcă" (același `POST`, idempotent). Nu se afirmă „nu s-a salvat", pentru că rezultatul este necunoscut |

---

## 5. Listă de verificare

- [x] Modelul datelor: entități, câmpuri cu sens, exemplu și regulă pentru valoare lipsă, relații.
- [x] Diagrama ER Mermaid cu cardinalități și apartenența datelor; utilizatorul este identitate externă, fără tabel local.
- [x] Informații stocate separate de valori derivate; `snake_case` stocat, `camelCase` în API, boolean direct (`active`).
- [x] Ordonarea Acțiunilor în tendințe este definită.
- [x] Fiecare acțiune din domeniu este asociată unui endpoint, cu parametri, validare, modele, exemple, coduri de stare și acces.
- [x] O singură structură de erori; `400` pentru intrare invalidă.
- [x] Proprietarul vine din autentificare, iar apartenența se verifică la fiecare operație privată.
- [x] Listele au limite de pagină, ordonare, filtre și informații pentru pagina următoare; sunt arătate o pagină filtrată și un rezultat gol.
- [x] Politicile comune: versiune, autentificare, paginare, `429`.
- [x] Apelurile către Collector sunt descrise ca integrări ale serverului; cache-ul nu are endpoint-uri.
- [x] Definiții în cod (secțiunea 3.1), dependențe și comanda de generare a `openapi.yaml` / `openapi.json`.
- [x] Fluxul clientului cu toate endpoint-urile și stările UI.
- [ ] Verificarea grafică în Swagger Editor și captura de ecran (secțiunea 3.3, de făcut de student).
