# Personal Investment Dashboard: Document de proiectare a sistemului (nivel înalt)

| | |
| --- | --- |
| **Stare** | Ciornă pentru revizuire |
| **Data** | 2026-11-29 |
| **Document conex** | `FEATURE-DESIGN.md`: colectarea datelor de piață (validare, progres salvat, recuperare după repornire) |
| **Cititori** | Ingineri care revizuiesc și implementează Dashboard-ul |

---

## 1. Problema și domeniul de aplicare

### Problema

Un investitor individual urmărește piața și acțiunile care îl interesează prin mai multe surse, fiecare cu alt format și altă vechime a datelor. Datele de piață vin de la un furnizor extern, cu o întârziere de aproximativ 15 minute, și pot fi invalide, limitate ca frecvență sau indisponibile. Dashboard-ul trebuie să ofere un singur loc în care Investitorul vede piața, detaliile unei Acțiuni și propriul Watchlist, cu o stare clară a datelor.

### Promisiunea produsului

> Personal Investment Dashboard ajută un Investitor individual să urmărească piața și acțiunile sale într-un singur loc, cu prețuri acceptate și întârziate, istoric zilnic și o stare clară a datelor, fără să treacă printre mai multe surse.

### Actori și părți interesate

| Participant | Rol | Relația cu sistemul |
| --- | --- | --- |
| Investitor autentificat | Actor direct | Răsfoiește piața, citește prețuri și istoric, administrează Watchlist-ul propriu |
| Furnizor de date de piață | Sistem extern | Trimite prețuri întârziate și date de referință; poate returna date invalide, poate limita cererile sau poate fi indisponibil |
| Furnizor de identitate | Sistem extern | Autentifică Investitorul și emite tokenul de acces; Dashboard-ul nu are tabel local de utilizatori |
| Proprietarul produsului | Parte interesată | Decide domeniul de aplicare, prioritățile și bugetul |
| Autoritatea de reglementare | Parte interesată | Poate impune reguli despre afișarea datelor financiare |
| Echipa de dezvoltare | Parte interesată | Implementează și operează sistemul |

### Obiective

1. **G1.** Investitorul consultă piața: Acțiuni în tendințe, filtrare și căutare după nume sau simbol.
2. **G2.** Investitorul vede detaliile unei Acțiuni și cel mai recent preț acceptat, cu ora furnizorului și starea lui (curent, învechit, indisponibil).
3. **G3.** Investitorul vede istoricul zilnic al prețurilor.
4. **G4.** Investitorul își administrează un Watchlist privat (citire, adăugare, eliminare).
5. **G5.** Sistemul arată clar când un preț este învechit sau indisponibil și nu îl prezintă niciodată ca fiind actual sau zero.

### Non-obiective

- Nu execută tranzacții de cumpărare sau vânzare și nu se conectează la brokeraj.
- Nu oferă recomandări, semnale de trading sau sfaturi financiare.
- Nu are alerte automate de preț, mai multe monede sau conturi, consolidare fiscală, SSE sau partajare publică.
- **Pozițiile din portofoliu și câștigul/pierderea** (parte din promisiunea inițială a produsului) nu sunt acoperite de acest document. Rămân o întrebare deschisă (R4).

### Constrângeri principale

- Datele sunt întârziate (aproximativ 15 min) și provin de la un singur furnizor extern, cu limite de frecvență încă necunoscute.
- Domeniu acceptat: aproximativ 5,700 de Acțiuni listate pe NYSE și NASDAQ, în USD; istoric păstrat 730 de zile.
- Identitatea Investitorului este externă: nu există tabel local de utilizatori și nici endpoint-uri de autentificare.
- Datele private ale unui Investitor nu sunt vizibile altui Investitor.
- Copiile din cache nu sunt sursă de adevăr.

---

## 2. Cerințe funcționale

### MUST

| ID | Cerință |
| --- | --- |
| FR-01 | Un Investitor autentificat poate lista Acțiuni (implicit în tendințe), le poate filtra după bursă, sector, capitalizare și variație zilnică și le poate căuta după nume sau simbol, în pagini cu număr limitat de elemente. |
| FR-02 | Investitorul poate citi detaliile unei Acțiuni (date de referință și metrici). |
| FR-03 | Investitorul poate citi cel mai recent preț acceptat al unei Acțiuni, cu ora furnizorului și o stare derivată: `current`, `stale` sau `unavailable`. |
| FR-04 | Investitorul poate citi istoricul zilnic al unei Acțiuni pentru un interval ales (de la 1 lună la 2 ani). |
| FR-05 | Investitorul poate citi, extinde și reduce propriul Watchlist. Adăugarea repetată a aceleiași Acțiuni nu creează duplicat și nu dă eroare. |
| FR-06 | Un preț lipsit, mai vechi decât limita acceptată sau al unei Acțiuni delistate se arată ca indisponibil, nu ca zero. |
| FR-07 | Orice cerere cere o identitate validă. Datele private se citesc și se modifică numai de proprietar, iar proprietarul se ia din autentificare, nu din cerere. |
| FR-08 | Market Data Collector actualizează periodic prețurile, validează datele furnizorului înainte de acceptare și păstrează ultimele date acceptate dacă sincronizarea eșuează. |
| FR-09 | Succesul unei modificări a Watchlist-ului se raportează doar după confirmarea scrierii. Dacă rezultatul nu poate fi confirmat, Investitorul primește un mesaj care nu afirmă nici succes, nici eșec. |

### SHOULD

| ID | Cerință |
| --- | --- |
| FR-10 | Când un cache cade, citirile continuă din stocare, în limita unei capacități de rezervă. Istoricul poate fi servit marcat `stale` cât timp se reîmprospătează. |
| FR-11 | Rezultatele din lista de tendințe au o ordine deterministă. |
| FR-12 | La `429` și `503`, clientul primește `Retry-After`. |

### MUST NOT

| ID | Cerință |
| --- | --- |
| FR-13 | O citire a Investitorului nu cere o cerere nouă către furnizorul de date. |
| FR-14 | Sistemul nu expune credențialele furnizorului și nu returnează date private ale altui Investitor. |
| FR-15 | Sistemul nu afișează un preț vechi ca fiind actual și nu înlocuiește un preț lipsă cu zero sau cu o valoare implicită. |

---

## 3. Calitate și volum

| ID | Măsură | Țintă | Condiție de funcționare | Ipoteze |
| --- | --- | --- | --- | --- |
| Q-01 | Latența citirii prețului unei Acțiuni | p50 ≤ 300 ms, p95 ≤ 2,000 ms | Măsurată în interiorul sistemului, la sarcina de proiectare, cu replici sănătoase | Cache local și Redis calde, sau citire din replică |
| Q-02 | Latența Overview, Filter, Search și Watchlist | p95 ≤ 1,500 ms | La fel | Citiri din replici (Watchlist de la lider) |
| Q-03 | Latența istoricului | p95 ≤ 2,500 ms | La fel | Interval de până la 2 ani, aproximativ 504 puncte |
| Q-04 | Disponibilitate | 99.9% în orele de tranzacționare (buget 8 min 11 s în 30 de zile), 99.5% în restul timpului (buget 2 h 55 min 3 s) | Orele de tranzacționare: 21 de zile × 6.5 ore în 30 de zile | „Disponibil" înseamnă că citirile de piață pot fi folosite. Un răspuns „preț indisponibil" este o stare de date, evaluată separat de latență |
| Q-05 | Actualitatea prețului | Un preț se afișează doar dacă are cel mult 20 min de la ora furnizorului. `current` până la 16 min, `stale` între 16 și 20 min, `unavailable` peste | Orice moment | Întârzierea normală a furnizorului este 15 min, plus un ciclu de sincronizare de 60 s |
| Q-06 | Consistența Watchlist-ului | Citirea propriilor scrieri | Același Investitor, aceeași sesiune | Datele private se citesc de la lider |
| Q-07 | Capacitate (citiri) | Nivel 1: 300 de utilizatori concurenți, aprox. 79 RPS (103 la deschiderea pieței). Nivel 2: 3,000, 792 RPS (1,030). Nivel 3: 30,000, 7,920 RPS (10,296) | Regim stabil și deschiderea pieței | Citirea prețului este aproximativ 76% din citiri. **Arhitectura actuală este dimensionată pentru nivelul 2** (preț: 600 RPS × 1.2 = 720 RPS), nivelul 3 nu este acoperit (R2) |
| Q-08 | Trafic către furnizor | Independent de numărul de Investitori | Orice sarcină | O trecere completă la 60 s, în pagini |
| Q-09 | Stocare | Aproximativ 279 MiB brute, fără indexuri, replici și backup | Domeniul de 5,700 de Acțiuni | Istoricul este calculat pe 730 de zile calendaristice, deci este o limită superioară (aproximativ 193 MiB pe zile de tranzacționare) |

---

## 4. Arhitectură

### 4.1 System View

```mermaid
flowchart LR
    I["Investitor<br/>Person"]
    D["Personal Investment Dashboard<br/>Software System"]
    F["Furnizor de date de piață<br/>External System"]
    IDP["Furnizor de identitate<br/>External System"]

    I -->|"Răsfoiește piața, citește prețuri și istoric, administrează Watchlist-ul"| D
    D -->|"Arată prețuri cu ora furnizorului, starea datelor și Watchlist-ul"| I
    I -->|"Se autentifică și primește un token de acces"| IDP
    D -->|"Obține cheile publice pentru verificarea tokenurilor"| IDP
    D -->|"Cere periodic prețuri și date de piață întârziate"| F
    F -->|"Returnează date, date invalide, limitare a cererilor sau nu răspunde"| D
```

### 4.2 Container View (privire de ansamblu)

```mermaid
flowchart LR
    I["Investitor<br/>Person"]
    IDP["Furnizor de identitate<br/>External System"]
    F["Furnizor de date de piață<br/>External System"]

    subgraph boundary["Personal Investment Dashboard"]
        LB["Load Balancer L7<br/>Distribuie cererile round robin către instanțele pregătite"]
        APP["Dashboard Application<br/>4 instanțe minim, fără stare locală, cache local L1<br/>Verifică identitatea, servește API-ul, citește și scrie datele clientului"]
        REDIS[("Redis<br/>Cache L2 pentru preț și istoric, fără persistență")]
        LEADER[("Dashboard Database: lider<br/>Primește toate scrierile și citirile Watchlist")]
        REPL[("Dashboard Database: 3 replici de citire<br/>Servesc citirile de piață, replicare asincronă")]
        COL["Market Data Collector<br/>1 proces programat<br/>Preia, validează și acceptă datele furnizorului"]
    end

    I -->|"HTTPS"| LB
    LB -->|"HTTP către instanțe pregătite"| APP
    I -->|"Autentificare"| IDP
    APP -->|"Chei publice pentru verificarea tokenurilor"| IDP
    APP -->|"Citește și scrie copii ale prețurilor și istoricului"| REDIS
    APP -->|"Citiri de piață"| REPL
    APP -->|"Citiri și scrieri Watchlist"| LEADER
    LEADER -->|"Replicare asincronă"| REPL
    COL -->|"HTTPS: cere date întârziate, cu credențiale păstrate pe server"| F
    COL -->|"Scrie date acceptate și progresul sincronizării într-o tranzacție"| LEADER
```

| Container | Responsabilitate |
| --- | --- |
| Load Balancer L7 | Distribuie cererile către instanțele care raportează `readiness`; scoate o instanță defectă din rotație |
| Dashboard Application | Verifică tokenul, validează intrarea, citește datele de piață (cache local, Redis, replici), citește și scrie Watchlist-ul la lider, calculează starea prețului, nu are stare locală |
| Redis | Copii ale prețurilor și istoricului, partajate între instanțe, pierdute la repornire fără pagubă |
| Dashboard Database (lider și replici) | Păstrează datele acceptate, datele private și starea sincronizării; liderul este singurul care scrie |
| Market Data Collector | Singurul care vorbește cu furnizorul de date, singurul care scrie date de piață, deține credențialele furnizorului |

### 4.3 Înregistrările care stabilesc starea importantă

| Stare | Înregistrarea care o stabilește | Cine o scrie | Când devine adevărată |
| --- | --- | --- | --- |
| Prețul acceptat al unei Acțiuni | `latest_price` (cu `provider_time`) | Market Data Collector | La commit-ul paginii pe lider |
| Progresul sincronizării | `sync_run` | Market Data Collector | În aceeași tranzacție cu datele paginii |
| Istoricul zilnic | `price_history_point` | Market Data Collector (sincronizare zilnică) | La commit pe lider |
| Apartenența la Watchlist | `watchlist_entry` | Dashboard Application, în numele proprietarului | La commit confirmat pe lider (punctul de succes) |
| Identitatea Investitorului | Tokenul emis de furnizorul de identitate | Furnizorul de identitate | Semnătura se verifică la fiecare cerere |
| Starea prețului (`current`, `stale`, `unavailable`) | Nu este stocată | Derivată la citire din `provider_time` | La fiecare citire |

Replicile, Redis și cache-ul local conțin doar **copii**: nu stabilesc nicio stare și pot fi pierdute fără pierdere de date.

---

## 5. Flux principal și defectări

### Parcursul Investitorului

Parcursul: Acțiuni în tendințe, apoi o Acțiune, apoi adăugarea în Watchlist. Diagrama arată limita sistemului.

```mermaid
sequenceDiagram
    autonumber
    participant I as Investitor
    participant D as Personal Investment Dashboard

    Note over I,D: Investitorul are un token de acces valid de la furnizorul de identitate
    I->>D: Deschide Acțiunile în tendințe
    alt Date de piață citite
        D-->>I: Pagină cu prețuri, ora furnizorului și starea fiecărui preț
    else Citire eșuată (stocare sau limită de rezervă depășită)
        D-->>I: 503 Datele nu pot fi citite acum, cu Retry-After
    end

    I->>D: Deschide o Acțiune (detalii, preț și istoric)
    D-->>I: Secțiuni independente, fiecare cu rezultat sau eroare proprie

    I->>D: Adaugă Acțiunea în Watchlist
    alt Scriere confirmată
        Note over D: PUNCT DE SUCCES: commit confirmat pe liderul bazei de date
        D-->>I: 201 Adăugată (200 dacă era deja prezentă)
    else Eroare explicită a stocării
        D-->>I: 503 Nu s-a salvat, se poate reîncerca
    else Confirmare pierdută sau timeout
        D-->>I: 503 Salvarea nu a putut fi confirmată
        I->>D: Verifică Watchlist-ul sau reîncearcă (operație idempotentă)
        D-->>I: Starea reală a Watchlist-ului
    end

    Note over I,D: Furnizorul de date nu este apelat pe niciuna dintre aceste căi
```

**Punctul de succes:** adăugarea în Watchlist reușește când scrierea este confirmată pe lider. O citire reușește când Investitorul primește date acceptate, cu ora furnizorului și starea prețului.

### Rezultatul vizibil la defectarea unei dependențe

| Dependență | Defectare | Ce vede Investitorul | Ce se păstrează |
| --- | --- | --- | --- |
| Furnizor de date | Timeout, limitare (429), date invalide sau indisponibil | Ultimul preț acceptat cu ora furnizorului, marcat „Învechit" între 16 și 20 min; „Preț indisponibil" peste 20 min. Restul aplicației funcționează | Ultimele date acceptate, neschimbate |
| Redis | Cădere | Citirile merg la replici, cu latență mai mare. Peste limita de rezervă, `503` cu `Retry-After` | Nimic de pierdut (doar copii) |
| Replică de citire | Cădere sau întârziere mare | Cererile merg la celelalte replici; capacitatea scade | Datele sunt pe lider și pe celelalte replici |
| Lider al bazei de date | Cădere | Modificările Watchlist-ului eșuează cu `503`. Citirile de piață continuă din replici, iar prețurile îmbătrânesc | Datele confirmate și replicate. Cele confirmate dar nereplicate se pot pierde (R3) |
| O instanță a aplicației | Cădere | Load Balancer o scoate din rotație; Investitorul nu observă nimic dacă mai există capacitate | Nu există stare locală |
| Furnizor de identitate | Cădere | Tokenurile deja emise rămân valide până la expirare (chei publice păstrate local). Autentificările noi eșuează | Nimic |

---

## 6. Soluții și decizie

### Cerințele de comparație

Cele două aranjamente se compară pe aceleași cerințe: FR-13 (nicio citire nu apelează furnizorul), Q-01 (latență), Q-04 (disponibilitate), Q-05 (actualitate), Q-08 (traficul către furnizor) și complexitatea de operare.

### Soluția A: citire din stocare și colector periodic

Market Data Collector sincronizează periodic (la 60 s) toate Acțiunile și scrie datele acceptate în bază. Dashboard Application citește doar din stocare și din cache. O citire nu cere niciodată o cerere nouă către furnizor.

### Soluția B: sincronizare la cerere prin colector

Dashboard Application cere datele de piață de la Market Data Collector, cu un termen-limită. Collector răspunde cu datele stocate sau, dacă lipsesc sau sunt prea vechi, sincronizează întâi cu furnizorul (o singură sincronizare activă per Acțiune, cu cotă), pe lângă verificările periodice.

### Comparație

| Criteriu | A: colector periodic | B: sincronizare la cerere |
| --- | --- | --- |
| FR-13 | Respectată | Încălcată: o citire poate declanșa o cerere către furnizor |
| Q-01 latență | Citire locală, din cache sau replică | La un miss, latența furnizorului se adaugă (până la termenul-limită) |
| Q-04 disponibilitate | Furnizorul căzut nu oprește citirile; efectul apare după 5 min, când prețurile devin indisponibile | Un furnizor căzut sau limitat afectează direct cererile cu miss |
| Q-05 actualitate | Toate Acțiunile se reîmprospătează uniform; o Acțiune nu poate fi reîmprospătată la cerere | Acțiunea cerută poate fi reîmprospătată imediat |
| Q-08 trafic către furnizor | Constant: aproximativ 12 cereri pe minut (pagini de 500 de simboluri, ipoteză) | Depinde de citiri; are nevoie de cote și deduplicare |
| Complexitate | Mai mică: un colector, un singur drum de citire | Mai mare: termene-limită, o singură sincronizare activă per Acțiune, cote, cale nouă între aplicație și colector |
| Consum | Reîmprospătează și Acțiunile pe care nu le citește nimeni | Reîmprospătează în principal ce se citește |

### Decizia

**Se alege soluția A.**

- **Motivul decisiv:** păstrează cerința FR-13 și face traficul către furnizor și disponibilitatea citirilor independente de traficul Investitorilor (de la 79 până la 10,296 RPS), în timp ce citirea rămâne cea mai simplă cale posibilă.
- **Consecință negativă acceptată:** un Investitor nu poate declanșa reîmprospătarea unui preț. După un eșec al furnizorului sau al unei sincronizări, prețul rămâne învechit și apoi indisponibil până la următoarea sincronizare reușită.
- **Când se reevaluează:** dacă măsurătorile arată că un număr semnificativ de Acțiuni ajung în starea `stale` din cauza sincronizărilor ratate, nu a furnizorului.

---

## 7. Riscuri și întrebări deschise

| ID | Element | Responsabil | Următoarea acțiune | Când trebuie rezolvat |
| --- | --- | --- | --- | --- |
| R1 | Limitele furnizorului sunt necunoscute (rata cererilor, dimensiunea maximă a unui lot, latența) | Dezvoltatorul Collector | Citește documentația furnizorului și măsoară o trecere completă de 5,700 de simboluri cu o cheie de test | Înainte de implementarea Collector (decide dimensiunea paginii) |
| R2 | Capacitatea nivelului 3 (30,000 de utilizatori, aprox. 7,920 RPS) nu este acoperită: designul curent ține 720 RPS la citirea prețului | Responsabilul de platformă | Test de încărcare cu rată fixă la 720 RPS și la un multiplu, apoi redimensionare | Înainte de a promite capacitate peste 3,000 de utilizatori |
| R3 | Replicarea este asincronă: o modificare confirmată a Watchlist-ului se poate pierde la căderea liderului | Responsabilul bazei de date | Decide între replică sincronă pentru datele private și riscul asumat, documentat | Înainte de producție |
| R4 | Pozițiile din portofoliu și câștigul/pierderea nu au design | Proprietarul produsului | Decide dacă intră în următoarea versiune și comandă un design separat | Înainte ca promisiunea produsului să fie declarată completă |
| R5 | Pragul de 16 min dintre `current` și `stale` nu are marjă (15 min + un ciclu de 60 s) și poate face unele Acțiuni să oscileze între stări | Dezvoltatorul Collector | Măsoară distribuția reală a întârzierii furnizorului și recalibrează pragul sau intervalul | Înainte de lansare |
| R6 | Backup și restaurare (obiective de recuperare) nu sunt modelate | Responsabilul bazei de date | Definește obiective de recuperare și procedura de restaurare | Înainte de producție |
| R7 | Reguli de afișare a datelor financiare și termenii furnizorului (mesajul de întârziere, redistribuire) | Proprietarul produsului | Verifică termenii furnizorului și cerințele autorității de reglementare | Înainte de lansarea publică |
| R8 | Încărcarea în avans a cache-ului înainte de deschiderea pieței expiră înainte de 09:30 dacă rulează la 09:29 (TTL de 30 s pentru prețuri) | Responsabilul de platformă | Reprogramează încărcarea sau o repetă periodic până la deschidere | Înainte de testul de deschidere a pieței |
| R9 | Estimarea istoricului pe 730 de zile calendaristice supraestimează volumul, fiindcă zilele de tranzacționare sunt aproximativ 504 | Autorul documentului | Corectează estimarea sau o marchează ca limită superioară | Acum |
| R10 | Ordinea „în tendințe" (variație zilnică absolută, volum mediu de cel puțin 100,000) este o ipoteză | Proprietarul produsului | Validează criteriul cu utilizatori sau alege altul | Înainte de lansare |
