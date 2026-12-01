"""Verifică coerența exemplelor: stare/vârstă, procente, ordonare, câmpuri interzise."""
import datetime as dt, json, base64
import examples as ex

NOW = dt.datetime(2026, 12, 1, 15, 0, 30, tzinfo=dt.timezone.utc)
parse = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
ok = True
def check(c, msg):
    global ok
    if not c: ok = False; print("EROARE:", msg)

def state_for(age): return "current" if age <= 960 else "stale" if age <= 1200 else "unavailable"

for name in [n for n in dir(ex) if n.startswith("PRICE_") and isinstance(getattr(ex, n), dict)
             and "state" in getattr(ex, n)]:
    p = getattr(ex, name)
    now = NOW + dt.timedelta(seconds=20) if name == "PRICE_NVDA_AFTER_ADD" else NOW
    if p["providerTime"]:
        age = int((now - parse(p["providerTime"])).total_seconds())
        check(age == p["ageSeconds"], f"{name}: ageSeconds {p['ageSeconds']} != {age}")
        check(parse(p["syncTime"]) >= parse(p["providerTime"]), f"{name}: syncTime < providerTime")
        check(state_for(age) == p["state"], f"{name}: stare {p['state']} != {state_for(age)}")
    if p["state"] == "unavailable":
        check(p["lastPrice"] is None and p["changePct"] is None and p["unavailableReason"], f"{name}: unavailable incomplet")
    else:
        prev = p["lastPrice"] - p["changeAbs"]
        check(abs(round(p["changeAbs"] / prev * 100, 2) - p["changePct"]) <= 0.01, f"{name}: changePct incoerent")
        check(p["unavailableReason"] is None, f"{name}: reason prezent")

# trending: |changePct| descrescător
t = [abs(i["price"]["changePct"]) for i in ex.PAGE_TRENDING["items"]]
check(t == sorted(t, reverse=True), "trending nu e descrescător")
check(len(ex.PAGE_TRENDING["items"]) == ex.PAGE_TRENDING["page"]["limit"], "limit trending")
check(len(ex.PAGE_FILTERED["items"]) == ex.PAGE_FILTERED["page"]["limit"], "limit filtrat")
check(all(i["sector"] == "Technology" and i["marketCap"] >= 10**12 for i in ex.PAGE_FILTERED["items"]), "filtru incalcat")
check(ex.PAGE_FILTERED["page"]["totalItems"] > len(ex.PAGE_FILTERED["items"]) and ex.PAGE_FILTERED["page"]["nextCursor"], "pagina filtrată fără pagină următoare")
check(ex.PAGE_EMPTY["items"] == [] and ex.PAGE_EMPTY["page"]["totalItems"] == 0 and ex.PAGE_EMPTY["page"]["nextCursor"] is None, "pagina goală")
# istoric
pts = ex.HISTORY_NVDA["points"]
check([p["date"] for p in pts] == sorted(p["date"] for p in pts), "istoric neordonat")
check(ex.HISTORY_NVDA["lastPointDate"] == pts[-1]["date"], "lastPointDate")
for p in pts: check(p["low"] <= min(p["open"], p["close"]) and p["high"] >= max(p["open"], p["close"]), f"OHLC {p['date']}")
check(ex.HISTORY_EMPTY["lastPointDate"] is None, "istoric gol")
# watchlist: addedAt descrescător, fără câmpuri de proprietar
w = [i["addedAt"] for i in ex.WATCHLIST_PAGE["items"]]
check(w == sorted(w, reverse=True), "watchlist neordonat")
FORBIDDEN = {"ownerId", "owner_id", "stockId", "stock_id", "syncRunId", "sync_run_id"}
def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            check(k not in FORBIDDEN, f"câmp intern expus: {k}"); walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
for n in dir(ex):
    v = getattr(ex, n)
    if n.isupper() and isinstance(v, (dict, list)) and not n.startswith("ERR_VALIDATION_BODY"): walk(v)
check("ownerId" not in ex.ADD_REQUEST and "addedAt" not in ex.ADD_REQUEST, "corp de intrare cu câmpuri de server")
# cursor decodabil
c = ex.CURSOR_MSFT; json.loads(base64.urlsafe_b64decode(c + "=" * (-len(c) % 4)))
# erori: aceeași structură
for n in dir(ex):
    if n.startswith("ERR_") and isinstance(getattr(ex, n), dict):
        e = getattr(ex, n)
        check(list(e) == ["error"] and set(e["error"]) == {"code", "message", "details", "requestId"}, f"{n}: structură")
print("TOATE VERIFICĂRILE AU TRECUT" if ok else "EXISTĂ ERORI")
