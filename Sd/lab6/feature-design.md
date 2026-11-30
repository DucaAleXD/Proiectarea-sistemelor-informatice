# Colectarea datelor de piață: validare, progres salvat și recuperare după repornire

Document de proiectare la nivel mediu pentru o funcționalitate a Personal Investment Dashboard.

| | |
| --- | --- |
| **Stare** | Ciornă pentru revizuire |
| **Data** | 2026-11-29 |
| **Document conex** | `SYSTEM-DESIGN.md`: cerințele FR-08, FR-13, FR-15, ținta Q-05 (actualitate), Q-08 (trafic către furnizor) și riscurile R1, R5 |
| **Cititori** | Ingineri care revizuiesc și implementează Market Data Collector |

---

## 1. De ce are nevoie de proiectare la nivel mediu

Funcționalitatea nu este o operație simplă de citire sau scriere. Ea cuprinde:

- **interacțiuni între mai multe părți:** Market Data Collector, un furnizor extern cu limite necunoscute, liderul bazei de date și depozitul de secrete, iar rezultatul ei determină ce văd toți Investitorii;
- **date stocate importante** (`latest_price`, `sync_run`) și reguli de corectitudine și de acces (scriere condiționată, progres atomic, un singur sincron activ, separarea rolurilor);
- **o cale normală și mai multe căi de defectare și recuperare** (limitare, timeout, date invalide, cădere a procesului, confirmare pierdută);
- **două moduri viabile** de a o realiza, cu consecințe diferite.

---

## 2. Domeniul funcționalității

| Intră | Nu intră |
| --- | --- |
| Sincronizarea periodică a prețurilor pentru toate Acțiunile active | Sincronizarea zilnică a datelor de referință și a istoricului (același tipar, document separat) |
| Validarea înregistrărilor și a paginilor primite | Alegerea furnizorului sau a planului lui comercial |
| Progres salvat și reluare după repornire | Invalidarea cache-urilor din aplicație (cache-urile expiră singure prin TTL) |
| Un singur proces activ | Interfața Investitorului și API-ul clientului |
| Metrici și alerte pentru sincronizare | Căutarea sau sortarea datelor (citirea este alt flux) |

---

## 3. Cerințe

### MUST

| ID | Cerință |
| --- | --- |
| FC-01 | La fiecare 60 s, Collector pornește sau continuă o trecere care cere prețurile tuturor Acțiunilor active, în pagini. |
| FC-02 | Fiecare înregistrare primită este validată înainte să fie acceptată (secțiunea 6.2). |
| FC-03 | Un preț acceptat înlocuiește prețul stocat numai dacă `provider_time` este mai mare decât cel stocat. |
| FC-04 | Datele unei pagini și progresul trecerii se salvează în aceeași tranzacție. |
| FC-05 | După o cădere sau repornire, trecerea continuă de la ultima pagină comisă, fără să ceară din nou paginile comise. |
| FC-06 | La un moment dat, un singur proces sincronizează prețurile. |
| FC-07 | La orice eșec, ultimele date acceptate rămân neschimbate. |
| FC-08 | Credențialele furnizorului există doar în Collector. |

### SHOULD

| ID | Cerință |
| --- | --- |
| FC-09 | O pagină cu peste 20% înregistrări invalide se respinge întreagă. Altfel se acceptă înregistrările valide, iar cele invalide își păstrează prețul anterior. |
| FC-10 | Collector respectă `Retry-After` și limitează reîncercările (backoff cu jitter). |
| FC-11 | Collector emite metrici și alerte (secțiunea 8). |

### MUST NOT

| ID | Cerință |
| --- | --- |
| FC-12 | Nu scrie zero sau o valoare implicită pentru un preț lipsă sau invalid. |
| FC-13 | Nu avansează progresul fără să comită datele paginii. |
| FC-14 | Nu este apelat de citirile Investitorilor, iar Dashboard Application nu scrie date de piață. |

### Măsuri și ținte

| ID | Măsură | Țintă | Condiție | Ipoteză |
| --- | --- | --- | --- | --- |
| M1 | Procentul Acțiunilor active în starea `current` (calculat din `now - provider_time`) | cel puțin 99% | Orele de tranzacționare, furnizor sănătos | Întârzierea furnizorului este stabilă la aproximativ 15 min |
| M2 | Durata unei treceri complete | cel mult 30 s | Furnizor sănătos | 12 pagini de 500 de simboluri, cel mult 1 s pe pagină (de măsurat, R1) |
| M3 | Timpul de preluare după căderea procesului | cel mult 90 s | Orice moment | Lease de 30 s plus un tick de 60 s |
| M4 | Scrieri care înlocuiesc un preț mai nou cu unul mai vechi | zero | Orice moment | Verificat prin test (secțiunea 9) |
| M5 | Alertă după treceri consecutive fără progres | avertizare după 2, critică după 3 | Orice moment | Vezi justificarea mai jos |

**Justificarea M5.** Cu o sincronizare la 60 s, un preț sănătos are cel mult aproximativ 16 min (15 min întârziere plus un ciclu). Fiecare trecere ratată adaugă aproximativ 1 min. Un preț devine indisponibil la peste 20 min, deci după aproximativ 5 treceri ratate. Alerta de avertizare după 2 treceri și cea critică după 3 lasă timp de reacție înainte ca prima Acțiune să devină indisponibilă.

---

## 4. Date stocate

### `latest_price` (existent, un rând per Acțiune)

| Câmp | Sens | Exemplu |
| --- | --- | --- |
| `stock_id` | Acțiunea | `2077` |
| `last_price` | Ultimul preț acceptat, USD | `198.40` |
| `change_abs`, `change_pct` | Variația zilnică | `6.20`, `3.23` |
| `provider_time` | Momentul observației la furnizor (UTC), baza regulii de actualitate | `2026-09-29T14:15:00Z` |
| `sync_time` | Momentul acceptării, după ceasul bazei de date (UTC) | `2026-09-29T14:30:00Z` |
| `sync_run_id` | Trecerea care a acceptat prețul | `8812` |

### `sync_run` (extins pentru progres și lease)

O înregistrare descrie o trecere prin lista de Acțiuni active, ordonată după `stock_id`.

| Câmp | Sens | Exemplu | Dacă lipsește |
| --- | --- | --- | --- |
| `sync_run_id` | Identificator | `8812` | Niciodată |
| `kind` | Tipul sincronizării; aici `prices` | `prices` | Niciodată |
| `status` | `running`, `completed` sau `failed` | `running` | Niciodată |
| `started_at` | Începutul trecerii (UTC) | `2026-09-29T14:30:00Z` | Niciodată |
| `finished_at` | Sfârșitul trecerii (UTC) | `2026-09-29T14:30:18Z` | `null` cât timp `status = running` |
| `page_size` | Numărul de simboluri pe pagină | `500` | Niciodată |
| `last_committed_stock_id` | `stock_id` al ultimei Acțiuni din ultima pagină comisă; următoarea pagină începe după el | `1520` | `0` la început |
| `pages_committed`, `pages_rejected`, `pages_skipped` | Contoare ale paginilor | `3`, `0`, `0` | `0` |
| `records_received`, `records_accepted` | Contoare ale înregistrărilor | `1500`, `1496` | `0` |
| `lease_holder` | Procesul care deține trecerea | `collector-7f2a` | `null` când nimeni nu o deține |
| `lease_expires_at` | Expirarea lease-ului (UTC), după ceasul bazei de date | `2026-09-29T14:30:30Z` | `null` când nimeni nu o deține |
| `reason` | Motivul unui `failed`: `credentials_rejected` | `null` | `null` |

Progresul se exprimă prin `stock_id`, nu prin poziție, ca o Acțiune nou listată sau delistată în timpul unei treceri să nu mute paginile.

---

## 5. Interacțiuni

```mermaid
flowchart LR
    F["Furnizor de date de piață<br/>External System"]
    SEC["Secret store<br/>Credențialele furnizorului"]
    OBS["Observabilitate<br/>Metrici și alerte"]
    LEADER[("Dashboard Database: lider")]
    REPL[("Dashboard Database: replici de citire")]
    APP["Dashboard Application<br/>Doar citire a datelor de piață"]

    subgraph COL["Market Data Collector"]
        SCH["Scheduler<br/>Tick la 60 s, preia lease-ul, decide reluarea sau o trecere nouă"]
        FET["Page Fetcher<br/>Cere o pagină, aplică timeout, reîncercări și Retry-After"]
        VAL["Page Validator<br/>Validează înregistrările, acceptă sau respinge pagina"]
        COM["Page Committer<br/>O tranzacție: scriere condiționată și progres"]
    end

    SCH -->|"Preia lease-ul, citește progresul"| LEADER
    SCH -->|"Pornește pagina următoare"| FET
    FET -->|"HTTPS: cere prețurile paginii"| F
    FET -->|"Citește credențialele"| SEC
    FET -->|"Pagina primită"| VAL
    VAL -->|"Înregistrări valide"| COM
    COM -->|"Scrie latest_price și sync_run într-o tranzacție"| LEADER
    COL -->|"Metrici"| OBS
    LEADER -->|"Replicare asincronă"| REPL
    APP -->|"Citește prețurile acceptate"| REPL
```

Dashboard Application nu apelează Collector și nu scrie date de piață. Singura legătură dintre ele este baza de date.

---

## 6. Proiectare

### 6.1 Parametri

| Parametru | Valoare | Observație |
| --- | --- | --- |
| Interval între tick-uri | 60 s | Un tick pornește o trecere nouă sau continuă una neterminată |
| Dimensiunea paginii | 500 de simboluri (aproximativ 12 pagini) | Ipoteză, depinde de R1 |
| Timeout pe cerere | 5 s | |
| Reîncercări pe pagină | 2, după 2 s și 4 s, plus jitter de 0-500 ms | Respectă `Retry-After` când există |
| Lease | 30 s, reînnoit înainte de fiecare cerere către furnizor | O pagină cu toate reîncercările durează cel mult aproximativ 21 s |
| Prag de respingere a paginii | peste 20% înregistrări invalide | |
| Sărirea unei pagini | După 3 tick-uri consecutive în care aceeași pagină eșuează | Evită blocarea restului Acțiunilor; Acțiunile sărite își păstrează prețul anterior |

### 6.2 Validare

| Nivel | Regulă | Rezultat |
| --- | --- | --- |
| Înregistrare | Schemă incorectă, preț lipsă sau mai mic sau egal cu zero, `provider_time` lipsă | Invalidă, exclusă |
| Înregistrare | Simbol necunoscut sau Acțiune inactivă | Invalidă, exclusă |
| Înregistrare | `provider_time` cu peste 5 min în viitor față de ceasul bazei | Invalidă, exclusă |
| Înregistrare | `provider_time` mai mic decât cel stocat | Invalidă, exclusă |
| Înregistrare | `provider_time` egal cu cel stocat | Nu este eroare: prețul rămâne neschimbat |
| Pagină | Format general incorect sau peste 20% înregistrări invalide | Pagina se respinge întreagă, se înregistrează în `pages_rejected`, progresul avansează |
| Pagină | Cel mult 20% invalide | Se acceptă înregistrările valide |

### 6.3 Calea normală

```mermaid
sequenceDiagram
    autonumber
    participant C as Market Data Collector
    participant F as Furnizor de date de piață
    participant DB as Dashboard Database (lider)

    Note over C: Tick la fiecare 60 s
    C->>DB: Tranzacție: preia lease-ul și citește sync_run activ sau creează unul nou
    alt Lease valid deținut de alt proces
        DB-->>C: Lease ocupat
        C->>C: Sare tick-ul, nicio cerere către furnizor
    else Lease obținut
        DB-->>C: sync_run și last_committed_stock_id
        loop Pentru fiecare pagină de până la 500 de Acțiuni active
            C->>DB: Citește simbolurile paginii (stock_id mai mare decât last_committed_stock_id)
            C->>F: Cere prețurile paginii (credențiale din secret store)
            F-->>C: Prețuri cu provider_time
            C->>C: Validează înregistrările și pagina
            C->>DB: Tranzacție: scriere condiționată în latest_price, actualizează progresul, contoarele și lease-ul
            DB-->>C: Commit confirmat
            Note over C,DB: Datele paginii devin vizibile după commit și replicare
        end
        C->>DB: Marchează sync_run completed
    end
```

### 6.4 Defectare și recuperare

```mermaid
sequenceDiagram
    autonumber
    participant C as Market Data Collector
    participant F as Furnizor de date de piață
    participant DB as Dashboard Database (lider)

    C->>F: Cere pagina 4
    alt Limitare (429)
        F-->>C: 429 și Retry-After
        C->>DB: Eliberează lease-ul, progresul rămâne la pagina 3
        Note over C: Tick-ul următor continuă cu pagina 4
    else Timeout sau 5xx
        C->>C: Reîncearcă de 2 ori, cu backoff și jitter
        C->>DB: Dacă toate eșuează, eliberează lease-ul, progres neschimbat
    else Pagină primită
        F-->>C: Prețuri
        C->>DB: Tranzacție: date și progres (pagina 4)
        alt Confirmare primită
            DB-->>C: Commit confirmat
        else Confirmare pierdută sau timeout
            Note over C,DB: Rezultat necunoscut
            C->>DB: Citește sync_run
            alt last_committed_stock_id a avansat
                DB-->>C: Pagina 4 este comisă, se continuă cu pagina 5
            else Neschimbat
                DB-->>C: Pagina 4 nu este comisă
                C->>C: Reia pagina 4, scrierea condiționată face reluarea inofensivă
            end
        end
    end

    Note over C: Cădere a procesului în mijlocul paginii 4
    C->>DB: Procesul nou preia sync_run la primul tick după expirarea lease-ului
    DB-->>C: last_committed_stock_id este ultimul din pagina 3
    C->>F: Cere din nou pagina 4, paginile 1-3 nu se cer din nou
```

Stările unui `sync_run`:

```mermaid
stateDiagram-v2
    [*] --> running: Tick, nu există trecere neterminată
    running --> running: Pagină comisă, lease reînnoit
    running --> running: Lease expirat, alt proces preia și continuă
    running --> completed: Ultima pagină comisă
    running --> failed: Furnizorul respinge credențialele
    failed --> running: După corectarea manuală a credențialelor
    completed --> [*]
```

| Situație | Comportament | Ce văd Investitorii |
| --- | --- | --- |
| 429 | Eliberează lease-ul, progres neschimbat, continuă la tick-ul următor | Prețurile rămân ultimele acceptate, cu vechimea calculată |
| Timeout sau 5xx după reîncercări | Aceeași alegere. După 3 tick-uri consecutive pe aceeași pagină, pagina se sare (`pages_skipped`) | La fel |
| Pagină cu peste 20% invalide | Se respinge întreagă, progresul avansează, se alertează dacă se repetă | Acțiunile paginii își păstrează prețul anterior |
| Cădere înainte de commit | Pagina nu este comisă, procesul nou o cere din nou | La fel, cu întârziere de până la 90 s (M3) |
| Confirmare de commit pierdută | Se citește `sync_run`: dacă progresul a avansat, pagina este comisă, altfel se reia | Nicio diferență |
| Liderul bazei de date nu răspunde | Collector se oprește și reîncearcă cu backoff. După schimbarea liderului, continuă din progresul salvat. Datele și progresul sunt în aceeași tranzacție, deci se pierd împreună, iar pagina se cere din nou | Prețurile îmbătrânesc; citirile continuă din replici |
| Credențiale respinse (401 sau 403) | `status = failed`, alertă critică | Prețurile îmbătrânesc până la intervenție |
| Două procese pornesc deodată | Lease-ul permite unuia singur să lucreze. Dacă ambele ar scrie aceeași pagină, scrierea condiționată face dublarea inofensivă | Nicio diferență |

### 6.5 Reguli de corectitudine și acces

| ID | Regulă | De ce |
| --- | --- | --- |
| CR-1 | Scriere condiționată: `latest_price` se actualizează doar dacă `provider_time` nou este mai mare decât cel stocat | O scriere întârziată sau repetată nu poate suprascrie un preț mai nou (M4) |
| CR-2 | Datele paginii și `sync_run` se scriu într-o singură tranzacție | Progresul nu poate depăși datele comise și nici invers |
| CR-3 | Pentru un `kind`, cel mult un `sync_run` este în starea `running` | Un singur proces activ (FC-06) |
| CR-4 | O înregistrare invalidă sau lipsă nu se scrie niciodată ca zero sau valoare implicită | Un preț lipsă rămâne lipsă (FC-12) |
| CR-5 | **Acces:** rolul de bază de date al Collector poate scrie datele de piață și `sync_run`. Rolul Dashboard Application are doar citire pe ele. Credențialele furnizorului sunt doar în secret store-ul Collector | Aplicația expusă Investitorilor nu poate altera datele de piață și nu poate scurge credențiale (FC-08, FC-14) |
| CR-6 | `sync_time`, lease-ul și verificarea „în viitor" folosesc ceasul bazei de date | Evită diferențele de ceas între procese |

### 6.6 Efectul asupra restului sistemului

- **Vizibilitate:** o pagină devine vizibilă citirilor după commit pe lider și după replicare. Cache-urile din aplicație o preiau la expirarea TTL-ului.
- **Prețuri din momente diferite:** în timpul unei treceri, Acțiunile paginilor deja comise au prețuri mai noi decât cele necomise. Lista „în tendințe" se poate reordona între două pagini ale unui Investitor, care deduplică după `symbol`.
- **Actualitate:** o Acțiune se actualizează o dată la 60 s dacă trecerea durează sub 60 s. Vechimea ei maximă este aproximativ 15 min plus 60 s, adică chiar pragul de 16 min dintre `current` și `stale`, **fără marjă**. De aceea unele Acțiuni pot oscila între cele două stări. Riscul este urmărit ca R5 în `SYSTEM-DESIGN.md` și în secțiunea 10.

---

## 7. Două moduri viabile și decizie

### Alternativa 1: trecere atomică

Collector cere toate cele aproximativ 5,700 de simboluri, validează totul și le scrie într-o singură tranzacție, la final. Nu se salvează progres. Dacă ceva eșuează, următorul tick reia trecerea de la început.

### Alternativa 2: trecere paginată cu progres salvat

Collector cere pagini de câte 500 de simboluri. Fiecare pagină este validată și comisă separat, într-o tranzacție care salvează și progresul. După o cădere, trecerea continuă de la ultima pagină comisă.

### Comparație

| Criteriu | 1: trecere atomică | 2: pagini cu progres salvat |
| --- | --- | --- |
| Dimensiunea cererii către furnizor | Mare; depinde de ce acceptă furnizorul (R1) | Limitată la 500 de simboluri |
| Dimensiunea tranzacției | Aproximativ 5,700 de rânduri | Aproximativ 500 de rânduri |
| Ce se repetă după o cădere sau o limitare | Toată trecerea | Doar pagina curentă |
| Vizibilitatea datelor noi | Totul deodată, după commit | Pagină cu pagină, deci cu momente diferite în aceeași trecere |
| Date invalide | Un lot invalid respinge toată trecerea | Efectul se limitează la pagină |
| Compatibilitate cu limitele furnizorului | Risc mare dacă furnizorul nu acceptă loturi mari | Risc mic |
| Complexitate | Mică: fără lease și fără progres | Mai mare: lease, progres, reluare |

### Decizia

**Se alege alternativa 2.**

- **Motivul decisiv:** limitele furnizorului nu sunt cunoscute (R1). Paginarea cu progres salvat nu repetă cererile deja comise după o limitare sau o cădere și ține tranzacțiile mici, iar datele proaspete ajung la cititori pe măsură ce sunt comise.
- **Consecință negativă:** în timpul unei treceri, Acțiunile au prețuri din momente diferite (cel mult o trecere diferență), iar designul are mai multă stare de întreținut (lease și progres) decât alternativa 1.
- **Când se reevaluează:** dacă măsurătorile din R1 arată că furnizorul acceptă toate simbolurile într-o singură cerere rapidă, fără limitări, alternativa 1 poate fi suficientă și mai simplă.

---

## 8. Observabilitate

| Metrică | Scop | Alertă |
| --- | --- | --- |
| Durata unei treceri | Verifică M2 | Peste 60 s |
| Pagini comise, respinse, sărite | Arată progresul și paginile problematice | Aceeași pagină respinsă sau sărită 3 treceri la rând |
| Latența și erorile cererilor către furnizor (timeout, 429, 5xx) | Arată starea furnizorului | Creștere susținută |
| Procentul înregistrărilor invalide | Detectează defecte la furnizor | Peste 5% într-o trecere |
| Vârsta maximă a unui preț (`now - provider_time`) și procentul Acțiunilor `current` | Verifică M1 și actualitatea | Procentul `current` sub 95% timp de 5 min în orele de tranzacționare |
| Treceri consecutive fără progres | Verifică M5 | Avertizare după 2, critică după 3 |
| Preluări de lease | Arată căderile de proces | Mai multe într-o oră |
| `status = failed` | Credențiale respinse | Critică imediat |

---

## 9. Plan de verificare

| Scenariu | Rezultat așteptat |
| --- | --- |
| Trecere normală cu furnizor sănătos | Toate paginile comise, `completed`, aproximativ 99% `current` |
| Cădere a procesului între două pagini | Procesul nou continuă de la ultima pagină comisă, paginile comise nu se cer din nou |
| Cădere în mijlocul unei pagini | Pagina se cere din nou, fără duplicate sau valori mixte |
| Confirmare de commit pierdută | Se citește progresul și nu se pierde nicio pagină, nu se duplică niciuna |
| 429 cu `Retry-After` | Nicio cerere înainte de termen, progres păstrat, continuare la tick-ul următor |
| Timeout repetat pe aceeași pagină | După 3 tick-uri pagina se sare, restul Acțiunilor se actualizează |
| Pagină cu 25% înregistrări invalide | Pagina se respinge, prețurile ei rămân neschimbate |
| Pagină cu 10% înregistrări invalide | Se acceptă cele valabile, cele invalide își păstrează prețul |
| `provider_time` mai vechi decât cel stocat | Prețul stocat rămâne (M4) |
| Două procese pornite simultan | Doar unul lucrează, cealaltă sare tick-ul |
| Rolul aplicației încearcă să scrie `latest_price` | Scrierea este refuzată |
| Furnizor căzut peste 20 min | Prețurile devin `unavailable`, apar alertele, după revenire se reîmprospătează toate |

---

## 10. Riscuri și întrebări deschise

| ID | Element | Responsabil | Următoarea acțiune | Când trebuie rezolvat |
| --- | --- | --- | --- | --- |
| F1 | Dimensiunea paginii și suportul pentru loturi mari (aceeași problemă ca R1 din `SYSTEM-DESIGN.md`) | Dezvoltatorul Collector | Măsoară cererile către furnizor cu pagini de 100, 500 și 1,000 de simboluri | Înainte de implementare |
| F2 | Pragul de 16 min nu are marjă (R5) | Dezvoltatorul Collector | Măsoară distribuția întârzierii furnizorului și alege pragul sau intervalul | Înainte de lansare |
| F3 | Regula de sărire a unei pagini după 3 tick-uri este o ipoteză | Dezvoltatorul Collector | Confirmă valoarea în testul cu furnizorul căzut | În timpul implementării |
| F4 | Retenția rândurilor `sync_run` (cât timp se păstrează) | Responsabilul bazei de date | Alege o retenție și un mod de arhivare | Înainte de producție |
| F5 | Folosirea ceasului bazei de date pentru lease și `sync_time` | Responsabilul bazei de date | Confirmă că baza aleasă oferă ceasul într-o tranzacție | Înainte de implementare |
| F6 | Sincronizarea zilnică a datelor de referință și a istoricului | Dezvoltatorul Collector | Scrie un document separat care reutilizează tiparul din acesta | Înainte de funcționalitatea de istoric |
| F7 | Acțiuni nou listate sau delistate în timpul unei treceri | Dezvoltatorul Collector | Verifică în test că progresul după `stock_id` nu pierde și nu repetă Acțiuni | În timpul implementării |

---

## 11. Modificări față de proiectarea anterioară

| Înainte | Acum | Motiv |
| --- | --- | --- |
| Un singur lot pentru toate Acțiunile | Pagini de 500 de simboluri | Limitele furnizorului sunt necunoscute (R1) |
| Pragul de 20% invalide aplicat lotului | Aplicat pe pagină | Defectul unei pagini nu respinge toate Acțiunile |
| `sync_run` cu `outcome` | `status`, progres (`last_committed_stock_id`), contoare și lease | Reluare după repornire și un singur proces activ |
| Scriere simplă a prețului | Scriere condiționată de `provider_time` | O scriere întârziată nu înlocuiește un preț mai nou |
| Alertă generală | Avertizare după 2 treceri fără progres, critică după 3 | Timp de reacție înainte ca prețurile să devină indisponibile |
