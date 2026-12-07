# Aplicație mobilă pentru monitorizarea tratamentului și sănătății: Document de proiectare a sistemului (nivel înalt)

| | |
| --- | --- |
| **Stare** | Versiune de lucru, în revizuire |
| **Data** | 2026-12-08 |
| **Autor** | Alex (Duca Alexandr), INFa-241 |
| **Cititori** | Ingineri care revizuiesc și implementează aplicația |

---

## 1. Problema și domeniul de aplicare

### Problema

Un pacient cu tratament de durată (de exemplu hipertensiune sau diabet) are de urmat mai multe medicamente la ore diferite și de urmărit măsurători (tensiune, glicemie, greutate). Notițele pe hârtie și memoria se pierd ușor: dozele sunt uitate, iar la vizita la medic nu există un istoric de încredere. Aplicația trebuie să funcționeze și fără conexiune la internet, pentru că un memento pierdut înseamnă o doză uitată.

### Promisiunea produsului

> Aplicația ajută un Pacient să urmeze corect tratamentul stabilit și să-și urmărească starea de sănătate într-un singur loc, cu mementouri la ora planificată, evidența administrărilor și istoricul măsurătorilor, chiar și fără conexiune la internet.

### Actori și părți interesate

| Participant | Rol | Relația cu sistemul |
| --- | --- | --- |
| Pacient autentificat | Actor direct | Definește planul de tratament, confirmă dozele, introduce măsurători, citește istoricul |
| Serviciu de identitate | Sistem extern | Autentifică Pacientul și emite jetonul de acces; sistemul nu are parole proprii |
| Serviciu de notificări push (FCM și APNs) | Sistem extern | Livrează o notificare silențioasă de sincronizare; nu este necesar pentru mementouri |
| Furnizor de date despre medicamente | Sistem extern | Oferă catalogul de denumiri, forme și concentrații; poate returna date invalide, poate limita cererile sau poate fi indisponibil |
| Proprietarul produsului | Parte interesată | Decide domeniul de aplicare, prioritățile și bugetul |
| Medicul curant | Parte interesată | Beneficiar indirect (primește istoricul exportat); nu folosește aplicația în v1 |
| Autoritatea de protecție a datelor | Parte interesată | Poate impune reguli despre datele de sănătate |
| Echipa de dezvoltare | Parte interesată | Implementează și operează sistemul |

### Obiective

1. **G1.** Pacientul își vede dozele programate pentru ziua curentă.
2. **G2.** Pacientul își definește un plan de tratament (medicament, doză, ore, perioadă).
3. **G3.** Pacientul primește mementouri la ora planificată, inclusiv fără rețea.
4. **G4.** Pacientul confirmă administrarea (luată, omisă) în cel mult două atingeri.
5. **G5.** Pacientul introduce măsurători și le vede în istoric.
6. **G6.** Pacientul vede clar ce este salvat doar pe telefon și ce este sincronizat.

### Non-obiective

- Nu pune diagnostice, nu recomandă doze și nu avertizează medical despre interacțiuni.
- Nu importă rețete din sisteme medicale și nu comandă medicamente.
- Nu partajează date cu medic sau aparținător și nu are cont de îngrijitor.
- Nu importă automat date de la dispozitive purtabile.
- Nu are versiune web și nu acceptă mai multe profiluri de pacient per cont.

### Constrângeri principale

- Datele de sănătate sunt o categorie specială de date cu caracter personal: criptare în tranzit și în repaus, acces doar pentru proprietar, consimțământ explicit.
- Mementourile și confirmarea dozelor trebuie să funcționeze offline.
- Sistemele de operare mobile limitează lucrul în fundal, alarmele exacte și numărul de notificări locale programate.
- Identitatea Pacientului este externă: nu există tabel local de credențiale și nici endpoint-uri de autentificare.
- Datele private ale unui Pacient nu sunt vizibile altui Pacient.
- Proiect pilot cu echipă mică: se alege cel mai mic set de componente care îndeplinește cerințele.
- Produsul nu este dispozitiv medical (nu interpretează datele). Această încadrare se confirmă (R3).

---

## 2. Cerințe funcționale

### MUST

| ID | Cerință |
| --- | --- |
| FR-01 | Pacientul poate crea, edita și închide o intrare în planul de tratament: medicament (din catalog sau introdus manual), doză, ore zilnice, dată de început și de sfârșit. |
| FR-02 | Aplicația afișează mementoul la ora locală programată (cu toleranță de ±1 min), inclusiv fără rețea și după repornirea telefonului. |
| FR-03 | Pacientul poate marca o doză programată ca luată sau omisă. Acțiunea funcționează offline. Repetarea aceleiași acțiuni nu creează o a doua înregistrare. |
| FR-04 | Pacientul poate introduce o măsurătoare (tip, valoare, unitate, moment). Valorile imposibile tehnic (de exemplu negative) sunt respinse cu un mesaj clar. |
| FR-05 | Pacientul vede istoricul administrărilor și al măsurătorilor pe interval de date, plus procentul de doze luate în ultimele 7 și 30 de zile. |
| FR-06 | Fiecare înregistrare arată starea „în așteptare" sau „sincronizat". „Sincronizat" apare numai după confirmarea serverului. |
| FR-07 | O înregistrare confirmată de server este vizibilă Pacientului pe oricare dintre dispozitivele lui după următoarea sincronizare. |
| FR-08 | Orice cerere către server cere o identitate validă. Datele private se citesc și se modifică numai de proprietar, iar proprietarul se ia din jeton, nu din cerere. |
| FR-09 | Catalog Sync Worker actualizează periodic catalogul de medicamente, validează datele furnizorului înainte de acceptare și păstrează ultimul catalog acceptat dacă sincronizarea eșuează. |
| FR-10 | Dacă rezultatul unei trimiteri nu poate fi confirmat, Pacientul vede un mesaj care nu afirmă nici succes, nici eșec. Retrimiterea este sigură. |

### SHOULD

| ID | Cerință |
| --- | --- |
| FR-11 | Căutare de medicamente în catalog. Dacă catalogul este indisponibil, introducerea manuală rămâne posibilă. |
| FR-12 | Amânarea unui memento cu 10 minute. |
| FR-13 | Blocarea aplicației cu PIN sau biometrie. |
| FR-14 | Export al istoricului într-un fișier pentru vizita la medic. |
| FR-15 | La `429` și `503`, clientul primește `Retry-After`. |

### MUST NOT

| ID | Cerință |
| --- | --- |
| FR-16 | Aplicația nu prezintă niciodată o valoare lipsă ca zero (o măsurătoare absentă nu este 0). |
| FR-17 | Aplicația nu afișează „sincronizat" înainte de confirmarea serverului. |
| FR-18 | Notificările push și mementourile de pe ecranul blocat nu conțin numele medicamentului sau valori de sănătate. |
| FR-19 | Datele de sănătate nu sunt trimise către analiză, publicitate sau terți. |
| FR-20 | Aplicația nu oferă sfaturi medicale (dozare, diagnostic, interacțiuni). |
| FR-21 | Sistemul nu expune credențialele furnizorului de catalog și nu returnează date private ale altui Pacient. |

---

## 3. Calitate și volum

| ID | Măsură | Țintă | Condiție de funcționare | Ipoteze |
| --- | --- | --- | --- | --- |
| Q-01 | Punctualitatea mementourilor: procent afișat în ±1 min de ora programată | Cel puțin 99% | Cu sau fără rețea, permisiune de notificări acordată | Depinde de sistemul de operare (economisirea bateriei); se măsoară pe dispozitive reale înainte de a fi promisă (R1) |
| Q-02 | Salvarea locală a confirmării: de la atingere la commit local | p95 ≤ 200 ms | Offline, pe dispozitive din lista de testare | Baza locală este SQLite criptat |
| Q-03 | Latența citirii planului și programului | p50 ≤ 200 ms, p95 ≤ 800 ms | Măsurată în interiorul Health API, la 55 RPS de vârf | Citiri de date private din lider |
| Q-04 | Latența unui lot de sincronizare (până la commit) | p95 ≤ 1,000 ms | La 25 RPS de scrieri de vârf | Lot mic, câteva evenimente |
| Q-05 | Latența istoricului pe 30 de zile | p95 ≤ 1,500 ms | La vârf | Aproximativ 135 de evenimente pe lună pe pacient |
| Q-06 | Disponibilitatea Health API | 99.9% în 30 de zile (buget 43 min 12 s) | Tot timpul | „Disponibil" înseamnă că sincronizarea și citirile pot fi folosite. Mementourile nu depind de API |
| Q-07 | Durabilitatea evenimentelor confirmate | Fără pierdere (RPO = 0) | Defectarea unui nod de bază de date | Replică sincronă pentru lider |
| Q-08 | Timp de revenire după defectarea liderului | ≤ 15 min | Promovarea replicii sincrone | Procedură de failover definită (R6) |
| Q-09 | Consistența | Citirea propriilor scrieri: după confirmare, următoarea citire a aceluiași Pacient arată modificarea. Între dispozitive: vizibilă în cel mult 60 s dacă celălalt este online, altfel la următoarea sincronizare | Datele private se citesc de la lider | Notificarea silențioasă este best effort |
| Q-10 | Actualitatea catalogului | `current` până la 36 h de la ultima acceptare, `stale` între 36 h și 7 zile, `unavailable` peste 7 zile | Sincronizare zilnică | La `unavailable` rămâne introducerea manuală. Pragurile sunt ipoteze |
| Q-11 | Confidențialitate | 0 câmpuri de sănătate în jurnale, notificări și analiză | Orice moment | Verificare la revizuire și test automat |
| Q-12 | Capacitate (cereri către server) | 55 RPS la vârf, 2.78 RPS în regim obișnuit; 2 instanțe Health API (N+1) | Vârf la 08:00 și 20:00 ora locală | Vezi „Volum de lucru" de mai jos |
| Q-13 | Trafic către furnizorul de catalog | Independent de numărul de Pacienți: o trecere completă la 24 h | Orice sarcină | Furnizorul oferă cereri în lot |
| Q-14 | Stocare | Aproximativ 43.1 GiB brute, fără indexuri, replici și backup | 100,000 de conturi, 3 ani de istoric | Limită superioară: toate conturile la ritmul pacienților activi |

### Volum de lucru

**Ipoteze (toate de verificat în pilot, R7):**

| Ipoteză | Valoare |
| --- | --- |
| Conturi înregistrate | 100,000 |
| Pacienți activi zilnic (DAU) | 30,000 (30%) |
| Fereastră de vârf | 08:00 și 20:00 ora locală, 15 min (900 s), pacienți dintr-un singur fus orar |
| Pacienți activi în fereastra de vârf | 25% din DAU = 7,500 |
| Factor de rafală în fereastră | 3, aplicat o dată |
| Doze programate pe pacient pe zi | 3 |
| Măsurători pe pacient pe zi | 1.5 |
| Capacitate a unei instanțe Health API | 250 RPS (de măsurat) |

**Cereri către server la vârf** (confirmările și măsurătorile merg în loturi de sincronizare):

| Flux | Cereri pe pacient în fereastră | Calcul | Rezultat |
| --- | --- | --- | --- |
| Citire plan și program | 1 | `7,500 x 1 / 900 x 3` | 25 RPS |
| Lot de sincronizare (scriere) | 1 | `7,500 x 1 / 900 x 3` | 25 RPS |
| Citire istoric | 0.2 | `7,500 x 0.2 / 900 x 3` | 5 RPS |
| **Total la vârf** | **2.2** | | **55 RPS** (30 RPS citiri, 25 RPS scrieri) |

**Regim obișnuit:** un pacient activ generează aproximativ 8 cereri pe zi (4 citiri de plan, 3 sincronizări, 1 istoric), deci `30,000 x 8 / 86,400` = **2.78 RPS**. Vârful este de aproximativ 20 de ori peste medie.

**Evenimente de scris la vârf:** `7,500 x 1.5 / 900 x 3` = 37.5 evenimente pe secundă, grupate în aproximativ 25 de scrieri pe secundă.

**Dimensionare:** `ceil(55 / 250)` = 1 instanță acoperă debitul. Se folosesc **2 instanțe** pentru disponibilitate (N+1), nu pentru debit. Nu se adaugă cache distribuit, coadă sau replici de citire: nu există presiune care să le justifice.

**Stocare:**

| Set de date | Calcul | Octeți |
| --- | --- | --- |
| Evenimente de administrare (100 B fiecare) | `100,000 x 3 x 365 x 3 ani x 100` | 32,850,000,000 |
| Măsurători (80 B fiecare) | `100,000 x 1.5 x 365 x 3 ani x 80` | 13,140,000,000 |
| Planuri de tratament (10 intrări de 250 B) | `100,000 x 10 x 250` | 250,000,000 |
| Catalog de medicamente (50,000 de intrări de 300 B) | `50,000 x 300` | 15,000,000 |
| **Total** | | **46,255,000,000 B (aprox. 43.1 GiB)** |

Creșterea zilnică la ritmul DAU: `30,000 x (3 x 100 + 1.5 x 80)` = 12,600,000 B (aprox. 12 MiB pe zi).

---

## 4. Arhitectură

### 4.1 System View

```mermaid
flowchart LR
    P["Pacient<br/>Person"]
    S["Treatment and Health Monitor<br/>Software System"]
    I["Serviciu de identitate<br/>External System"]
    N["Serviciu de notificări push<br/>External System: FCM și APNs"]
    C["Furnizor de date despre medicamente<br/>External System"]

    P -->|"Definește planul, confirmă dozele, introduce măsurători, citește istoricul"| S
    S -->|"Arată program, mementouri, stare de sincronizare și istoric"| P
    P -->|"Se autentifică"| I
    I -->|"Emite jeton semnat pentru Pacient"| S
    S -->|"Trimite notificare silențioasă de sincronizare, fără date de sănătate"| N
    N -->|"Livrează notificarea pe telefon"| S
    S -->|"Cere periodic catalogul de medicamente"| C
    C -->|"Returnează catalog, date invalide, limitare a cererilor sau nu răspunde"| S
```

### 4.2 Container View (privire de ansamblu)

```mermaid
flowchart LR
    P["Pacient<br/>Person"]
    I["Serviciu de identitate<br/>External System"]
    N["Serviciu de notificări push<br/>External System"]
    C["Furnizor de date despre medicamente<br/>External System"]

    subgraph boundary["Treatment and Health Monitor"]
        app["Mobile App<br/>Container: iOS și Android<br/>UI, mementouri locale, programul zilei, sincronizare"]
        local[("Local Device Store<br/>Container: bază locală criptată<br/>Copia planului, evenimente în așteptare, istoric recent")]
        api["Health API<br/>Container: aplicație backend, 2 instanțe<br/>Verifică identitatea, validează, acceptă evenimente, servește plan și istoric"]
        worker["Catalog Sync Worker<br/>Container: proces programat<br/>Preia, validează și acceptă catalogul, deține credențialele furnizorului"]
        db[("Health Database<br/>Container: bază de date, lider și replică sincronă<br/>Planuri, evenimente, măsurători, catalog acceptat, stare sincronizare")]
    end

    P -->|"Atinge, confirmă doze, introduce măsurători"| app
    app -->|"Citește și scrie local, fără rețea"| local
    app -->|"Autentificare OIDC"| I
    app -->|"HTTPS cu jeton: trimite loturi de evenimente, citește plan și istoric"| api
    api -->|"Verifică semnătura jetonului cu cheile publice"| I
    api -->|"Citește și scrie planuri, evenimente, măsurători, într-o tranzacție"| db
    api -->|"După commit trimite notificare silențioasă, best effort"| N
    N -->|"Livrează notificarea"| app
    worker -->|"HTTPS: cere catalogul, cu credențiale păstrate pe server"| C
    worker -->|"Scrie catalogul acceptat și starea sincronizării într-o tranzacție"| db
```

| Container | Responsabilitate | Date pe care le deține |
| --- | --- | --- |
| Mobile App | Interfață, programarea mementourilor locale, calculul programului zilei din plan, trimiterea evenimentelor în loturi cu reîncercări | Nimic definitiv: copii locale și evenimente în așteptare |
| Local Device Store | Funcționare offline, criptată cu o cheie protejată de sistemul de operare | Copia planului, evenimente neconfirmate, istoric recent |
| Health API | Autentificare, validare, verificarea proprietarului, acceptarea idempotentă a evenimentelor | Fără stare locală: instanțele sunt interschimbabile |
| Catalog Sync Worker | Preluare periodică, validare, acceptare sau respingere a catalogului | Starea sincronizării catalogului |
| Health Database | Sursa de adevăr pentru datele Pacientului și pentru catalogul acceptat | Toate datele definitive |

### 4.3 Înregistrările care stabilesc starea importantă

| Înregistrare | Se consideră stabilită când | Chei și reguli |
| --- | --- | --- |
| Eveniment de administrare (luată, omisă) | Commit în Health Database | `client_event_id` generat pe telefon, unic: o repetare nu creează duplicat. Un singur rezultat final pe doză programată |
| Măsurătoare | Commit în Health Database | `client_event_id` unic, proprietar din jeton |
| Plan de tratament | Commit în Health Database, cu număr de versiune | Editarea pornind de la o versiune veche este respinsă (conflict) |
| Catalog acceptat | Commit al tranzacției din Catalog Sync Worker | Un lot respins nu modifică datele acceptate anterior |
| *Nu stabilesc starea* | Mementoul local programat, notificarea push, copiile locale | Sunt derivate sau auxiliare și se pot reconstrui din Health Database |

---

## 5. Flux principal și defectări

### Parcursul Pacientului: primește mementoul și confirmă doza luată

```mermaid
sequenceDiagram
    autonumber
    participant P as Pacient
    participant App as Mobile App
    participant Local as Local Device Store
    participant API as Health API
    participant DB as Health Database

    Note over App: Mementoul programat local se declanșează la ora planului, fără rețea
    P->>App: Atinge Luat pentru doza programată
    App->>Local: Scrie evenimentul cu client_event_id, doza și momentul, stare în așteptare
    Local-->>App: Commit local
    App-->>P: Doză înregistrată, în așteptare sincronizare

    App->>API: Trimite lotul de evenimente cu jetonul Pacientului

    alt Jeton lipsă sau expirat
        API-->>App: 401
        App-->>P: Autentifică-te pentru sincronizare, datele rămân pe telefon
    else Jeton valid
        API->>API: Validează evenimentele și verifică proprietarul dozei
        alt Eveniment invalid sau doză care nu aparține Pacientului
            API-->>App: Rezultat respins pe eveniment, cu motiv
            App-->>P: Înregistrarea necesită corectare
        else Evenimente valide
            API->>DB: Tranzacție: inserează evenimentele noi, ignoră client_event_id deja acceptate
            alt Defectare a bazei sau timeout
                DB-->>API: Eroare
                API-->>App: 503 cu Retry-After
                App->>App: Păstrează în așteptare, reîncearcă cu pauze crescătoare și jitter
                App-->>P: Rămâne în așteptare sincronizare
            else Commit confirmat
                DB-->>API: Commit confirmat
                Note over API,DB: PUNCT DE SUCCES al sistemului: evenimentul este acceptat
                API-->>App: Lista client_event_id acceptate
                App->>Local: Marchează sincronizat
                App-->>P: Stare Sincronizat
            end
        end
    end

    Note over App,API: Dacă confirmarea se pierde, aplicația retrimite aceleași client_event_id, iar serverul răspunde că sunt deja acceptate
```

### Punctul de succes

- **Pentru Pacient:** „Doză înregistrată" apare după commit-ul local. Pacientul nu trebuie să atingă din nou și nu depinde de rețea. Starea rămâne „în așteptare" până la confirmarea serverului (FR-06, FR-17).
- **Pentru sistem:** evenimentul este stabilit numai după commit-ul din Health Database. Abia atunci apare „Sincronizat", intră în statistici și devine vizibil pe alte dispozitive.

### Rezultatul vizibil la defectarea unei dependențe

| Dependență | Defectare | Ce vede Pacientul | Ce se întâmplă cu datele |
| --- | --- | --- | --- |
| Health API sau Health Database | Indisponibil sau timeout | Doza este „în așteptare sincronizare", fără mesaj de eroare blocant | Rămân în Local Device Store și se retrimit automat |
| Rețea sau confirmare | Răspunsul se pierde | Rămâne „în așteptare" până la o nouă încercare | Retrimiterea cu aceleași `client_event_id` nu creează duplicate |
| Serviciu de identitate | Jeton expirat și serviciul nu răspunde | „Autentifică-te pentru sincronizare" | Mementourile și confirmările locale continuă; sincronizarea se reia după autentificare |
| Serviciu de notificări push | Indisponibil | Nicio schimbare la mementouri | Alt dispozitiv se actualizează la următoarea deschidere sau sincronizare |
| Furnizor de date despre medicamente | Indisponibil sau date invalide | Căutarea folosește ultimul catalog acceptat cu eticheta de actualitate, apoi „catalog indisponibil" și introducere manuală | Catalogul acceptat anterior rămâne neschimbat |

---

## 6. Soluții și decizie

### Cerințele de comparație

Cele două aranjamente se compară pe aceleași cerințe: FR-02 și Q-01 (mementouri fără rețea), FR-03 și FR-06 (confirmare offline, stare corectă), Q-09 (consistență între dispozitive), FR-18 și FR-19 (confidențialitate), Q-06 (disponibilitate) și complexitatea de operare.

### Soluția A: client subțire, mementouri și stare pe server

Planul și programul trăiesc numai pe server. Serverul trimite notificări push la ora dozei. Aplicația cere serverului lista dozelor și îi trimite fiecare confirmare imediat.

### Soluția B: offline-first, mementouri locale și sincronizare idempotentă

Telefonul păstrează o copie criptată a planului, programează local mementourile și scrie confirmările local. Un client de sincronizare trimite loturi de evenimente cu `client_event_id`. Serverul le acceptă idempotent. Notificarea push este doar un impuls de sincronizare, nu mecanismul mementourilor.

### Comparație

| Criteriu | A: client subțire | B: offline-first |
| --- | --- | --- |
| FR-02, Q-01 memento fără rețea | Nu: depinde de livrarea push și de rețea | Da: notificare locală |
| FR-03 confirmare offline | Nu: cere conexiune | Da: salvare locală, sincronizare ulterioară |
| Q-09 consistență între dispozitive | Imediată, sursă unică | La sincronizare, cel mult 60 s dacă celălalt dispozitiv este online |
| FR-18 confidențialitate | Conținutul notificării trece prin furnizorul de push | Conținutul mementoului rămâne pe dispozitiv |
| Q-06 disponibilitate | Mementourile depind de API și de push | Mementourile nu depind de server |
| Date pe telefon | Puține | Copie locală de protejat |
| Complexitate | Mai mică: o singură sursă de adevăr | Mai mare: sincronizare, conflicte, versiuni |
| Cost de dezvoltare | Mai mic | Mai mare |

### Decizia

**Se alege soluția B (offline-first).**

- **Motivul decisiv:** cerințele centrale ale produsului (FR-02 și FR-03) trebuie să funcționeze fără rețea și fără livrarea push. Soluția A nu le poate garanta, iar un memento pierdut înseamnă o doză uitată, exact riscul pe care produsul îl reduce.
- **Consecință negativă acceptată:** complexitate de sincronizare și de conflicte. Aceeași doză poate fi marcată pe două dispozitive cu rezultate diferite, iar planul editat pe două dispozitive cere versiuni și o regulă de rezolvare. În plus, telefonul păstrează date de sănătate, deci securitatea dispozitivului devine parte din model.
- **Reguli care limitează consecința:** evenimente idempotente cu `client_event_id`, un singur rezultat final pe doză, plan cu număr de versiune, stocare locală criptată.
- **Când se reevaluează:** dacă prototipul arată că mementourile locale nu ating Q-01 pe dispozitivele țintă (R1), se reia comparația cu o variantă hibridă, în care serverul trimite și notificări push de rezervă.

---

## 7. Riscuri și întrebări deschise

| ID | Element | Responsabil | Următoarea acțiune | Când trebuie rezolvat |
| --- | --- | --- | --- | --- |
| R1 | Punctualitatea mementourilor locale poate scădea la economisirea bateriei sau fără permisiunea de alarme exacte | Responsabilul mobil | Prototip pe 3 mărci de telefoane, măsurarea abaterii față de ora programată | Înainte de proiectarea detaliată a mementourilor (FR-02) |
| R2 | Limita de notificări locale programate pe iOS (64 în așteptare) | Responsabilul mobil | Definește o fereastră mobilă (de exemplu zilele următoare), reprogramată la fiecare deschidere | Înainte de implementarea programului zilei |
| R3 | Baza juridică și consimțământul pentru datele de sănătate, inclusiv dacă produsul rămâne în afara categoriei dispozitivelor medicale | Autorul documentului, împreună cu un consilier juridic | Verifică legislația aplicabilă și redactează textul de consimțământ | Înainte de orice utilizator real (beta) |
| R4 | Regula de conflict pentru aceeași doză marcată diferit pe două dispozitive | Proprietarul produsului | Decide între „luată are prioritate" și „primul eveniment câștigă" | Înainte de înghețarea contractului API de sincronizare |
| R5 | Sursa, licența și limitele cererilor ale catalogului de medicamente sunt necunoscute | Responsabilul backend | Alege furnizorul, verifică licența, formatul și limitele, măsoară o trecere completă cu o cheie de test | Înainte de proiectarea Catalog Sync Worker |
| R6 | Procedura de failover și de backup nu sunt definite (Q-07, Q-08) | Responsabilul bazei de date | Definește obiective de recuperare și procedura de restaurare | Înainte de producție |
| R7 | Cifrele de volum (DAU, vârf, dimensiuni de înregistrări) sunt ipoteze | Proprietarul produsului | Contoare agregate fără date de sănătate în pilot, recalcularea secțiunii 3 | După prima lună de pilot, înaintea oricărui mecanism de scalare |
| R8 | Fusuri orare și trecerea la ora de vară: mementouri la „ora locală" sau la un moment fix | Responsabilul mobil | Alege modelul (oră locală flotantă) și testează la schimbarea orei | Înainte de modelul de date al programului |
| R9 | Ștergerea contului și retenția datelor, inclusiv în copiile de siguranță | Responsabilul datelor personale | Definește termenul de ștergere și regula pentru backup-uri | Înainte de beta |
