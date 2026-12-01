# Laboratorul 5: Modelează Dashboard-ul și definește-i API-ul

Domeniu de aplicare: consultarea pieței, Acțiuni în tendințe, filtrare și căutare, detaliile Acțiunilor, cel mai recent preț acceptat, istoricul zilnic și Watchlist-ul privat (citire, adăugare, eliminare). Comenzile, deținerile, profitul și pierderea, SSE și partajarea publică nu fac parte din laborator.

Valorile din exemple sunt ilustrative. Momentul de referință al exemplelor este `2026-12-01T15:00:30Z`, imediat după o sincronizare reușită a prețurilor la `15:00:00Z`. Politica de actualitate preluată din laboratoarele anterioare: un preț este `current` până la 16 minute de la `providerTime`, `stale` între 16 și 20 de minute și `unavailable` peste 20 de minute.

Fișiere predate: `SOLUTION.md`, `main.py`, `examples.py`, `requirements.txt`, `check_examples.py`, `openapi.yaml` și `openapi.json` (generate cu comanda din secțiunea 3).

---

## 1. Modelul datelor

### 1.1 Entități

| Entitate | Scop | Identitate |
| --- | --- | --- |
| `stock` | Acțiunea listată din domeniul acceptat (aproximativ 5,700) | `stock_id` (intern); simbolul `symbol` este unic |
| `stock_metrics` | Metrici pentru filtrare și sortare: capitalizare, minim/maxim pe 52 de săptămâni, volum mediu | `stock_id` |
| `latest_price` | Cel mai recent preț ACCEPTAT de Collector, un singur rând per Acțiune | `stock_id` |
| `price_history_point` | Un punct zilnic OHLCV pentru fiecare zi de tranzacționare | (`stock_id`, `trading_date`) |
| `watchlist_entry` | Apartenența unei Acțiuni la Watchlist-ul unui utilizator | (`owner_id`, `stock_id`) |
| `sync_run` | Înregistrare internă a unei sincronizări făcute de Market Data Collector | `sync_run_id` |

Utilizatorul este o **identitate externă**: `owner_id` este claim-ul `sub` din token. Nu există tabel local `user` și nici endpoint-uri de autentificare. Fiecare utilizator are un singur Watchlist, deci nu este nevoie de o entitate separată pentru listă: lista unui utilizator este mulțimea intrărilor `watchlist_entry` cu `owner_id` respectiv.

### 1.2 Câmpurile fiecărei entități

Coloana „Dacă lipsește" spune ce înseamnă absența valorii și cum apare în API. Un preț sau o metrică lipsă nu devine niciodată `0`.

**`stock`** — relații: are 0..1 `stock_metrics`, 0..1 `latest_price`, 0..N `price_history_point`, 0..N `watchlist_entry`.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Identificator intern stabil, neexpus în API | `2077` | Niciodată |
| `symbol` | Simbol bursier unic, majuscule | `NVDA` | Niciodată |
| `company_name` | Denumirea companiei | `NVIDIA Corporation` | Niciodată |
| `exchange` | Bursa de listare: `NYSE` sau `NASDAQ` | `NASDAQ` | Niciodată |
| `sector` | Sectorul clasificat de furnizor | `Technology` | `null`; Acțiunea nu trece de filtrul `sector` |
| `industry` | Industria | `Semiconductors` | `null` |
| `currency` | Moneda de cotare; în v1 doar `USD` | `USD` | Niciodată |
| `active` | `false` pentru o Acțiune delistată | `true` | Niciodată; implicit `true` |
| `listing_date` | Data listării | `1999-01-22` | `null` |

**`stock_metrics`** — reîmprospătate o dată pe zi, odată cu datele de referință. Relație: aparține unui `stock` (1:1 opțional).

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Referință către `stock` | `2077` | Niciodată |
| `market_cap` | Capitalizarea de piață, USD, număr întreg | `4580000000000` | `null`; exclusă de filtrele de capitalizare, ultima la sortare |
| `week52_low` | Minimul pe 52 de săptămâni, USD | `86.62` | `null` |
| `week52_high` | Maximul pe 52 de săptămâni, USD | `212.19` | `null` |
| `avg_volume` | Volumul mediu zilnic, în acțiuni | `180000000` | `null`; Acțiunea nu este eligibilă pentru tendințe |

**`latest_price`** — ultimul preț acceptat. Relații: aparține unui `stock` (1:1 opțional) și unui `sync_run` (cel care l-a acceptat).

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Referință către `stock` | `2077` | Niciodată |
| `last_price` | Ultimul preț acceptat, USD | `188.40` | Rândul nu există |
| `change_abs` | Variația zilnică absolută, USD | `5.90` | Rândul nu există |
| `change_pct` | Variația zilnică în procente (`3.23` înseamnă 3.23%) | `3.23` | Rândul nu există |
| `provider_time` | Momentul observației la furnizor (UTC); baza regulii de actualitate | `2026-12-01T14:45:00Z` | Rândul nu există |
| `sync_time` | Momentul în care Collector a acceptat prețul (UTC) | `2026-12-01T15:00:00Z` | Rândul nu există |
| `sync_run_id` | Sincronizarea care a acceptat prețul | `8812` | Rândul nu există |

Dacă nu s-a primit niciodată un preț, rândul nu există, iar API-ul răspunde cu starea `unavailable` și motivul `noPriceReceived`. Un rând se înlocuiește doar dacă `provider_time` nou este mai mare decât cel stocat (scriere condiționată), ca o scriere întârziată să nu suprascrie un preț mai nou.

**`price_history_point`** — un punct pe zi de tranzacționare; relație: aparține unui `stock`; retenție 730 de zile.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `stock_id` | Referință către `stock` | `2077` | Niciodată |
| `trading_date` | Ziua de tranzacționare (parte din identitate) | `2026-11-30` | Niciodată |
| `open`, `high`, `low`, `close` | Prețurile zilei, USD | `182.30`, `184.10`, `181.60`, `182.50` | Ziua nu are punct (weekend, sărbătoare); niciodată `0` |
| `volume` | Volumul zilei, în acțiuni | `171300000` | Ziua nu are punct |

**`watchlist_entry`** — relație: aparține unui `stock` și unei identități externe.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `owner_id` | Proprietarul (claim-ul `sub`); niciodată preluat din cerere | `user_7f3a9c` | Niciodată |
| `stock_id` | Acțiunea urmărită | `2077` | Niciodată |
| `added_at` | Momentul adăugării (UTC), setat de server | `2026-11-12T08:41:19Z` | Niciodată |

Perechea (`owner_id`, `stock_id`) este unică: adăugarea repetată nu creează duplicat.

**`sync_run`** — intern, neexpus clienților; scris doar de Market Data Collector.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `sync_run_id` | Identificator | `8812` | Niciodată |
| `kind` | `prices`, `reference` sau `history` | `prices` | Niciodată |
| `started_at` | Începutul sincronizării (UTC) | `2026-12-01T15:00:00Z` | Niciodată |
| `finished_at` | Sfârșitul (UTC) | `2026-12-01T15:00:02Z` | `null` cât timp rulează |
| `outcome` | `accepted`, `rejected` sau `failed` | `accepted` | Niciodată |
| `reason` | Motivul unui `rejected` sau `failed`: `provider_timeout`, `rate_limited`, `invalid_batch`, `storage_error` | `null` | `null` la `accepted` |
| `records_received` | Înregistrări primite de la furnizor | `5700` | `null` dacă nu s-a primit răspuns |
| `records_accepted` | Înregistrări rămase după validare | `5690` | `null` dacă nu s-a primit răspuns |
| `latest_provider_time` | Cel mai mare `provider_time` din lotul acceptat | `2026-12-01T14:45:00Z` | `null` dacă nu s-a acceptat nimic |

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

Cardinalități: o Acțiune are cel mult un rând de metrici și cel mult un ultim preț, dar mai multe puncte de istoric și poate apărea în Watchlist-urile mai multor utilizatori; un utilizator are mai multe intrări în Watchlist; o sincronizare poate accepta prețurile mai multor Acțiuni. `EXTERNAL_IDENTITY` este desenată doar ca să arate cine deține datele private; nu este tabel local.

### 1.4 Apartenența datelor

| Entitate | Scrie | Citește | Private |
| --- | --- | --- | --- |
| `stock`, `stock_metrics`, `price_history_point` | Market Data Collector (sincronizare zilnică) | Dashboard Application, copii din cache | Nu |
| `latest_price` | Market Data Collector, singurul care scrie | Dashboard Application, copii din cache | Nu |
| `sync_run` | Market Data Collector | Doar Collector și operatorii | Intern |
| `watchlist_entry` | Dashboard Application, în numele proprietarului | Dashboard Application, doar pentru proprietar | Da: nu intră în cache partajat |

### 1.5 Informații stocate și valori derivate

| Valoare din API | Tip | Cum se obține |
| --- | --- | --- |
| `price.ageSeconds` | Derivată | Momentul citirii minus `provider_time` |
| `price.state` | Derivată | Din `ageSeconds` și `active`: `current` până la 960 s, `stale` între 960 și 1,200 s, `unavailable` peste 1,200 s, fără rând sau delistat |
| `price.unavailableReason` | Derivată | `delisted` (din `active`), `tooOld` (din vârstă), `noPriceReceived` (rând absent) |
| Text afișat în UI (`Întârziat 15 min`, `Învechit`, `Preț indisponibil`) | Derivată, în UI | Din `price.state` |
| `page.totalItems` | Derivată | Numărul de elemente care respectă filtrele |
| `page.nextCursor` | Derivată | Cursor opac construit din ultimul element al paginii |
| Cheia de sortare `trending` | Derivată | `abs(change_pct)` |
| `lastPointDate` | Derivată | Maximul `trading_date` din răspuns |
| `sourceSyncedAt` | Derivată | `finished_at` al ultimului `sync_run` de tip `history` cu `outcome = accepted` |
| `stale` (la istoric) | Derivată | `true` dacă răspunsul vine dintr-o copie mai veche de 10 minute |

Nu se stochează nimic din ce este derivat: `delay_label`, de exemplu, nu există în baza de date.

Conversia numelor (stocat `snake_case` -> API `camelCase`): `company_name` -> `companyName`, `market_cap` -> `marketCap`, `week52_low` -> `week52Low`, `week52_high` -> `week52High`, `avg_volume` -> `avgVolume`, `listing_date` -> `listingDate`, `last_price` -> `lastPrice`, `change_abs` -> `changeAbs`, `change_pct` -> `changePct`, `provider_time` -> `providerTime`, `sync_time` -> `syncTime`, `trading_date` -> `date`, `added_at` -> `addedAt`. Booleanul rămâne `active`. Marcajele temporale sunt ISO 8601 în UTC. `stock_id`, `owner_id` și `sync_run_id` nu apar în API.

### 1.6 Ordonarea listei de Acțiuni în tendințe

`sort=trending` ordonează după **variația zilnică absolută** `abs(changePct)`, descrescător, deci o scădere mare contează la fel ca o creștere mare. Sunt eligibile numai Acțiunile active, cu preț `current` sau `stale` și cu `avgVolume` de cel puțin 100,000 de acțiuni (prag ales ca ipoteză, ca Acțiunile foarte puțin tranzacționate să nu domine lista). Egalitatea se rezolvă după `avgVolume` descrescător, apoi după `symbol` crescător, deci ordinea este deterministă. Acțiunile cu preț `unavailable` nu apar în tendințe, dar apar în celelalte liste.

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

Sunt 7 operații pe 6 căi. Consultarea pieței, tendințele, filtrarea și căutarea sunt același endpoint, diferențiat prin parametri.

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

Lista conține doar Acțiuni active. Fiecare element are un `price` compact, cu starea lui. Răspunsul nu conține date private și este identic pentru toți utilizatorii.

Pagină filtrată: `GET /api/v1/stocks?sector=Technology&minMarketCap=1000000000000&limit=2` (trei potriviri, prima pagină are două):

```json
{
  "items": [
    {
      "symbol": "NVDA",
      "companyName": "NVIDIA Corporation",
      "exchange": "NASDAQ",
      "sector": "Technology",
      "active": true,
      "marketCap": 4580000000000,
      "price": {
        "lastPrice": 188.4,
        "changeAbs": 5.9,
        "changePct": 3.23,
        "providerTime": "2026-12-01T14:45:00Z",
        "syncTime": "2026-12-01T15:00:00Z",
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
      "marketCap": 3560000000000,
      "price": {
        "lastPrice": 478.3,
        "changeAbs": -8.9,
        "changePct": -1.83,
        "providerTime": "2026-12-01T14:42:00Z",
        "syncTime": "2026-12-01T14:57:00Z",
        "state": "stale",
        "ageSeconds": 1110,
        "unavailableReason": null
      }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "eyJrIjoxLjgzLCJ2IjoyMjAwMDAwMCwicyI6Ik1TRlQifQ",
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
      "marketCap": 4580000000000,
      "price": {
        "lastPrice": 188.4,
        "changeAbs": 5.9,
        "changePct": 3.23,
        "providerTime": "2026-12-01T14:45:00Z",
        "syncTime": "2026-12-01T15:00:00Z",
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
      "marketCap": 1170000000000,
      "price": {
        "lastPrice": 352.1,
        "changeAbs": -10.7,
        "changePct": -2.95,
        "providerTime": "2026-12-01T14:45:00Z",
        "syncTime": "2026-12-01T15:00:00Z",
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
      "marketCap": 3560000000000,
      "price": {
        "lastPrice": 478.3,
        "changeAbs": -8.9,
        "changePct": -1.83,
        "providerTime": "2026-12-01T14:42:00Z",
        "syncTime": "2026-12-01T14:57:00Z",
        "state": "stale",
        "ageSeconds": 1110,
        "unavailableReason": null
      }
    }
  ],
  "page": {
    "limit": 3,
    "nextCursor": "eyJrIjoxLjgzLCJ2IjoyMjAwMDAwMCwicyI6Ik1TRlQifQ",
    "totalItems": 4973
  }
}
```

#### `GET /api/v1/stocks/{symbol}`: detaliile unei Acțiuni

`symbol`: 1-5 litere, opțional un sufix `.X` sau `-X` (de exemplu `BRK.B`), fără diferență majuscule/minuscule. Întoarce și Acțiuni delistate (`active=false`). Simbol necunoscut: `404`.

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
  "marketCap": 4580000000000,
  "week52Low": 86.62,
  "week52High": 212.19,
  "avgVolume": 180000000
}
```

#### `GET /api/v1/stocks/{symbol}/price`: cel mai recent preț acceptat

Citește doar ultimul preț acceptat din stocare: **nu declanșează nicio cerere către furnizor**. Un preț `unavailable` (lipsă, delistat sau peste 20 de minute) este o stare a datelor, deci răspunsul este `200` cu câmpurile de preț `null`. Defectarea stocării este `503`. Prețul lipsă nu este niciodată `0`.

Preț `current`:

```json
{
  "symbol": "NVDA",
  "currency": "USD",
  "price": {
    "lastPrice": 188.4,
    "changeAbs": 5.9,
    "changePct": 3.23,
    "providerTime": "2026-12-01T14:45:00Z",
    "syncTime": "2026-12-01T15:00:00Z",
    "state": "current",
    "ageSeconds": 930,
    "unavailableReason": null
  }
}
```

Preț `unavailable` (ultima observație are peste 20 de minute):

```json
{
  "symbol": "NVDA",
  "currency": "USD",
  "price": {
    "lastPrice": null,
    "changeAbs": null,
    "changePct": null,
    "providerTime": "2026-12-01T14:35:00Z",
    "syncTime": "2026-12-01T14:50:00Z",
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

Nu este paginat: cel mult circa 504 de puncte (2 ani de tranzacționare), ordonate crescător după dată. Exemplul este trunchiat la 2 puncte, pentru lizibilitate.

```json
{
  "symbol": "NVDA",
  "currency": "USD",
  "range": "1M",
  "granularity": "1d",
  "points": [
    {
      "date": "2026-11-27",
      "open": 181.2,
      "high": 183.9,
      "low": 180.7,
      "close": 182.1,
      "volume": 98400000
    },
    {
      "date": "2026-11-30",
      "open": 182.3,
      "high": 184.1,
      "low": 181.6,
      "close": 182.5,
      "volume": 171300000
    }
  ],
  "lastPointDate": "2026-11-30",
  "sourceSyncedAt": "2026-11-30T21:35:00Z",
  "stale": false
}
```

Fără istoric (Acțiune recent listată): `200` cu `points: []`.

```json
{
  "symbol": "NEWC",
  "currency": "USD",
  "range": "1Y",
  "granularity": "1d",
  "points": [],
  "lastPointDate": null,
  "sourceSyncedAt": null,
  "stale": false
}
```

#### `GET /api/v1/watchlist/items`: citirea Watchlist-ului propriu

| Parametru | Obligatoriu | Implicit | Validare |
| --- | --- | --- | --- |
| `symbol` | Nu | fără | Dacă este prezent, întoarce cel mult o intrare (verificare de apartenență) |
| `limit` | Nu | `50` | întreg între 1 și 100 |
| `cursor` | Nu | prima pagină | `page.nextCursor` anterior |

Cele mai noi intrări primele (`addedAt` descrescător, apoi `symbol`). Nu există parametru de proprietar. Intrarea unei Acțiuni delistate rămâne în listă, cu `active=false` și preț `unavailable`.

```json
{
  "items": [
    {
      "symbol": "AAPL",
      "companyName": "Apple Inc.",
      "exchange": "NASDAQ",
      "active": true,
      "addedAt": "2026-11-12T08:41:19Z",
      "price": {
        "lastPrice": 281.4,
        "changeAbs": 1.4,
        "changePct": 0.5,
        "providerTime": "2026-12-01T14:45:00Z",
        "syncTime": "2026-12-01T15:00:00Z",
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
      "addedAt": "2026-10-30T17:02:44Z",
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

Corpul `WatchlistAddRequest` conține doar `symbol` (1-7 caractere, aceeași formă ca mai sus). **Nu conține** `ownerId` sau `addedAt`: le controlează serverul. Orice câmp necunoscut este respins cu `400`.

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
  "addedAt": "2026-12-01T15:00:50Z",
  "price": {
    "lastPrice": 188.4,
    "changeAbs": 5.9,
    "changePct": 3.23,
    "providerTime": "2026-12-01T14:45:00Z",
    "syncTime": "2026-12-01T15:00:00Z",
    "state": "current",
    "ageSeconds": 950,
    "unavailableReason": null
  }
}
```

`200 OK` (același corp) când Acțiunea era deja în Watchlist: operația este idempotentă, fără duplicat și fără eroare.

Ordinea verificărilor: identitate, validare, permisiune, scriere. Succesul se raportează doar după confirmarea scrierii. Dacă scrierea eșuează sau confirmarea se pierde, răspunsul este `503`, iar clientul verifică prin `GET /api/v1/watchlist/items?symbol=...` sau reîncearcă (operația este idempotentă). Mesajul „nu s-a salvat" nu se afirmă când rezultatul este necunoscut.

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
- **Proprietarul vine din autentificare**: `owner_id` este claim-ul `sub`. Nicio cale, niciun parametru și niciun corp nu conțin proprietarul, deci un utilizator nu poate indica Watchlist-ul altuia. Un `ownerId` trimis în corp este respins cu `400`.
- **Apartenența se verifică la fiecare citire și modificare**: interogările către `watchlist_entry` filtrează întotdeauna după `owner_id` din token, iar scrierea și ștergerea folosesc același `owner_id`.
- Datele de piață sunt aceleași pentru orice utilizator autentificat și pot fi servite din copii din cache. Datele din Watchlist sunt private: nu se pun în cache partajat și se citesc de la liderul bazei de date, ca un utilizator să-și vadă propriile scrieri.

### 2.5 Politici comune ale API-ului

**1. Versiunea API-ului.** Versiunea este în cale: `/api/v1/...`.

- Schimbare **compatibilă** (rămâne în v1): un câmp nou în răspuns (de exemplu `industry` în `StockSummary`), un parametru opțional nou, un endpoint nou. Clientul ignoră câmpurile necunoscute și tratează o valoare necunoscută de enum ca `unavailable`.
- Schimbare **incompatibilă** (cale nouă `/api/v2/...`): eliminarea sau redenumirea unui câmp (de exemplu `lastPrice` devine `price`), schimbarea tipului sau a sensului (de exemplu `changePct` din procent în fracție), un parametru nou obligatoriu, schimbarea pragurilor de actualitate. v1 rămâne disponibil pe perioada de depreciere anunțată prin antetele `Deprecation` și `Sunset`.

**2. Mecanismul de autentificare.** OAuth 2.0 cu un furnizor de identitate extern; clientul trimite `Authorization: Bearer <JWT>`. Serverul verifică semnătura, `exp` și `aud`, fără stare locală în instanță, deci orice instanță poate valida orice token. API-ul nu are endpoint-uri de înregistrare, autentificare sau reîmprospătare.

**3. Paginare și limite de frecvență `429`.**

- Paginare: `limit` (implicit 20 la Acțiuni, 50 la Watchlist, maxim 100) și `cursor` opac. Clientul nu construiește și nu interpretează cursorul. `page.nextCursor` este `null` la ultima pagină, iar `page.totalItems` este numărul de elemente care respectă filtrele. Dacă între două cereri are loc o sincronizare, granițele paginilor la `trending` se pot muta: clientul deduplică după `symbol`.
- La `429` clientul așteaptă valoarea din `Retry-After` plus un jitter de 0-500 ms, apoi reîncearcă. Dacă antetul lipsește, începe de la 1 s și dublează timpul la fiecare încercare. Cel mult 3 reîncercări. Operațiile sunt idempotente, deci sunt sigure la reîncercare. După a treia încercare eșuată, clientul arată eroarea și oferă reîncercarea manuală.

### 2.6 Integrări ale serverului (fără endpoint-uri pentru client)

- **Market Data Collector -> furnizor de date**: cerere HTTPS în lot, periodică (la 60 s pentru prețuri, zilnic pentru date de referință și istoric), cu credențialele păstrate pe server, timeout și respectarea lui `Retry-After`. Clientul nu o declanșează și nu o vede.
- **Market Data Collector -> Dashboard Database**: scrie `latest_price` (condiționat de `provider_time`), `price_history_point`, `stock`, `stock_metrics` și `sync_run`, într-o tranzacție per lot.
- **Dashboard Application -> Dashboard Database și cache**: citește datele acceptate. Copiile din cache nu au endpoint-uri pentru client.
- Nicio citire a clientului nu apelează furnizorul și nu apelează Collector.

---

## 3. OpenAPI generat din codul sursă

Framework: **FastAPI** (Python 3.10+) cu Pydantic v2. Rutele, modelele, validarea, erorile, autentificarea (OAuth 2.0 cu scopuri) și exemplele sunt definite în cod: `main.py` (rute, modele, erori, autentificare) și `examples.py` (exemplele JSON, aceleași care apar în acest document). Funcțiile fără logică sunt marcate `NOT IMPLEMENTED` și răspund `501`.

**Dependențe** (`requirements.txt`):

```text
fastapi>=0.115
pydantic>=2.7
pyyaml>=6.0
uvicorn>=0.30
openapi-spec-validator>=0.7   # doar pentru verificare, opțional
```

**Comanda de generare** (scrie `openapi.yaml` și `openapi.json` lângă `main.py`):

```bash
pip install -r requirements.txt
python main.py
```

Verificarea validității documentului (opțional): `openapi-spec-validator openapi.yaml`.

Vizualizare locală (opțional): `uvicorn main:app --reload`, apoi `http://127.0.0.1:8000/docs`.

Alegeri de implementare:

- Câmpurile API sunt `camelCase` printr-un generator de alias-uri Pydantic; parametrii cu nume compuse (`minMarketCap`) au alias explicit.
- Eroarea de intrare este `400` cu structura comună. Răspunsul implicit `422` al FastAPI și schemele lui (`HTTPValidationError`, `ValidationError`) sunt eliminate din document în `custom_openapi()`.
- `WatchlistAddRequest` are `extra="forbid"` și nu conține `ownerId` sau `addedAt`.
- Exemplele din document: pagină filtrată, listă goală și tendințe la `GET /api/v1/stocks`; preț `current` și `unavailable` la `/price`; istoric cu puncte și fără puncte; Watchlist cu Acțiune delistată și verificare de apartenență; `201` și `200` la `POST`; câte un exemplu de eroare pentru `400`, `401`, `403`, `404`, `429` și `503`.

### 3.1 Verificări efectuate

- `py_compile` a trecut pentru `main.py` și `examples.py`, iar toate numele din `examples.py` folosite în `main.py` există.
- `python check_examples.py` verifică coerența exemplelor: `ageSeconds` corespunde cu `providerTime` la momentul de referință, `state` respectă pragurile de 16 și 20 de minute, `changePct` corespunde cu `changeAbs` și prețul anterior, tendințele sunt ordonate după `abs(changePct)`, pagina filtrată respectă filtrele, istoricul este ordonat, Watchlist-ul este ordonat după `addedAt`, niciun exemplu nu expune `owner_id`, `stock_id` sau `sync_run_id`, iar toate erorile au aceeași structură. Rezultat: toate verificările au trecut.

### 3.2 Verificarea în instrumentul de vizualizare

Am generat documentul cu `python main.py`, l-am importat în Swagger Editor (https://editor.swagger.io/) și l-am comparat cu inventarul din secțiunea 2.1:

- Sunt 7 operații pe 6 căi: 4 sub `Market` și 3 sub `Watchlist`, toate cu autentificare.
- Exemplele de la `GET /api/v1/stocks` (pagină filtrată, listă goală, tendințe) și exemplul de eroare `400` apar corect.

![Lista operațiilor în Swagger Editor](swagger-operations.png)

![Exemple de răspuns în Swagger Editor](swagger-screenshot.png)

---

## 4. Flux al clientului

```text
Open trending Stocks -> open one Stock for more market data -> add it to Watchlist
```

**Setări comune:** URL de bază `https://api.dashboard.example`, toate căile încep cu `/api/v1`. Fiecare cerere poartă `Authorization: Bearer <access token>` obținut de la furnizorul de identitate extern, cu scopurile `market:read watchlist:read watchlist:write`. Momentul exemplelor: `2026-12-01T15:00:30Z`.

### 4.1 Endpoint-urile în ordinea apelurilor

| Pas | Apel | Răspuns |
| --- | --- | --- |
| 1 | `GET /api/v1/stocks?limit=3` | `200`, exemplul „Tendințe": NVDA, TSLA, MSFT, `totalItems` 4973 |
| 2a | `GET /api/v1/stocks/NVDA` | `200`, exemplul `StockDetail` |
| 2b | `GET /api/v1/stocks/NVDA/price` | `200`, preț `current`, `ageSeconds` 930 |
| 2c | `GET /api/v1/stocks/NVDA/history?range=1M` | `200`, exemplul `PriceHistory` |
| 2d | `GET /api/v1/watchlist/items?symbol=NVDA` | `200`, `items: []` (nu este încă în Watchlist) |
| 3 | `POST /api/v1/watchlist/items` cu corpul `{ "symbol": "NVDA" }` | `201`, exemplul „adăugată" |

La deschiderea ecranului cu detaliile, cererile 2a-2d pornesc în paralel. Cererile de date de piață pentru acest ecran sunt 2a, 2b și 2c; cererea 2d decide dacă butonul arată „Adaugă în Watchlist" sau „În Watchlist".

Pasul 1:

```http
GET /api/v1/stocks?limit=3 HTTP/1.1
Host: api.dashboard.example
Authorization: Bearer eyJhbGciOi...
Accept: application/json
```

Răspuns: `200 OK`, corpul din exemplul „Tendințe" din secțiunea 2.2.

Pasul 3:

```http
POST /api/v1/watchlist/items HTTP/1.1
Host: api.dashboard.example
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json

{ "symbol": "NVDA" }
```

Răspuns: `201 Created`, corpul din exemplul `201` de la `POST /api/v1/watchlist/items` din secțiunea 2.2.

### 4.2 Ce afișează UI-ul

**Ecranul cu Acțiuni în tendințe (pasul 1)**

| Situație | Ce afișează UI-ul |
| --- | --- |
| La încărcare | Rânduri schelet (skeleton), fără valori |
| Succes | Un rând per Acțiune: simbol, denumire, preț, variație colorată după semn și eticheta stării prețului (`current`: „Întârziat 15 min", `stale`: „Învechit", `unavailable`: „Preț indisponibil", fără număr) |
| Listă goală | „Nicio Acțiune găsită" și butonul „Resetează filtrele" |
| Cerere eșuată | `401`: trimitere la autentificare. `429`: așteaptă `Retry-After` și reîncearcă automat (cel mult 3 ori), cu mesaj discret „Se reîncearcă…". `503` sau rețea căzută: banner „Datele nu pot fi încărcate acum" și buton „Reîncearcă"; dacă exista o listă anterioară, rămâne afișată |

**Ecranul cu detaliile unei Acțiuni (pașii 2a-2d)**

Secțiunile se încarcă independent: o secțiune eșuată nu le blochează pe celelalte.

| Secțiune | La încărcare | Succes | Gol | Eroare |
| --- | --- | --- | --- | --- |
| Antet (2a) | Schelet | Simbol, denumire, bursă, sector, capitalizare, minim și maxim pe 52 de săptămâni | Câmpurile `null` se afișează ca „-" | `404`: „Acțiune necunoscută" și revenire la listă. Altfel „Reîncearcă" |
| Preț (2b) | Schelet | Preț, variație și ora furnizorului, cu eticheta stării | `unavailable`: „Preț indisponibil" și ora ultimei observații, dacă există. Niciodată 0 | `503`: „Prețul nu poate fi citit acum" și „Reîncearcă" |
| Istoric (2c) | Schelet al graficului | Grafic zilnic. `stale: true` adaugă „Se actualizează…" | `points: []`: „Nu există istoric" | „Graficul nu poate fi încărcat" și „Reîncearcă", fără efect asupra prețului |
| Buton Watchlist (2d) | Dezactivat | `items` nevid: „În Watchlist". Gol: „Adaugă în Watchlist" | | Buton dezactivat cu „Nu se poate verifica", reîncercare automată |

**Adăugarea în Watchlist (pasul 3)**

| Situație | Ce afișează UI-ul |
| --- | --- |
| La încărcare | Buton dezactivat cu indicator, ca să nu se trimită de două ori |
| Succes (`201` sau `200`) | „În Watchlist"; la `200` nu apare nicio eroare, pentru că Acțiunea era deja acolo |
| Listă goală | Nu se aplică |
| Cerere eșuată | `400` sau `404`: mesaj lângă buton, iar butonul rămâne „Adaugă". `401`: autentificare, apoi reîncercare. `429`: așteaptă `Retry-After` și reîncearcă. `503` sau expirarea timpului: „Nu am putut confirma salvarea" cu două acțiuni, „Verifică" (`GET /api/v1/watchlist/items?symbol=NVDA`) și „Reîncearcă" (același `POST`, idempotent). Nu se afirmă „nu s-a salvat", pentru că rezultatul este necunoscut |
