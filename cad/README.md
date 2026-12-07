# Carcasa Lerna v2, model 3D de printat

Versiunea 2 (10-17 noiembrie 2026) e făcută pe piesele tale: ESP32 cu USB-C (30 de pini), ecranul KMR-1.8 (16 pini), amplificatorul PAM8610, LM2596, 2 difuzoare „45310” de 4 Ω, butoanele tale colorate pentru A și B, întrerupătorul rotund, microfonul MAX9814 și alimentator de 12 V.

**17 nov:** ecranul cu 8 pini nu se aprinde, așa că locașul e refăcut pentru **KMR-1.8**, cel albastru cu 16 pini și slot de card:
- sticla e aceeași (standard 1,8"), deci deschiderea din față rămâne; ea fixează ecranul;
- placa KMR e mai mare (cam 44 × 48 mm din poze). Pozele nu dau cota mai precis de ±2 mm, așa că în spate am lăsat loc pentru o placă de până la 54 × 47. Cele 2 nervuri sunt doar baraje pentru lipiciul cald;
- pinii stau în stânga; în spatele feței e un șanț de 0,9 mm pentru lipiturile pinilor;
- ecranul e cu 1,5 mm mai sus, ca placa mai mare să nu ajungă la piulița lui A și la cruce;
- **platoul de test e refăcut**: are câte un loc de probă pentru fiecare piesă (vezi mai jos).

**21 nov, după platoul de test:**
- butoanele mari: gaura e acum **12,6** (cea care s-a potrivit);
- mufa DC rotundă: gaura e acum **12**;
- microfonul: 7 găuri de **2,4 mm** în loc de 1,2 (cele mici nu ieșeau la print);
- **ecranul**: cote luate din fișa panoului QDTFT1801, nu din poze: 46,70 × 34,70 × 2,4. Deschiderea e acum 47,5 × 35,5, rama neagră 56 × 44;
- **difuzorul**: e cel din comanda ta AliExpress (AUIN, aug. 2024, „1.75 Inch Full Range Speaker 4 Ohm 15W Neodymium 48MM”): rama **48 × 48**, adânc 30, deschidere 45, găuri la **38 × 38**. Difuzoarele s-au mutat cu 1 mm spre exterior, inelul pe care stă rama are 46 interior, camerele au 208 cm³;
- `out/lerna_test2.3mf` = test scurt doar cu ecranul, difuzorul și microfonul (15 min, 6,7 g): difuzorul se potrivește perfect;
- șanțul pentru lipiturile pinilor ecranului merge acum până în deschiderea sticlei (lipiturile sunt mai aproape de sticlă decât arătau pozele); `out/lerna_test3.3mf` = doar felia ecranului (8,5 min, 3,7 g).

**16 nov:** după pozele tale:
- **A și B** sunt acum 2 dintre butoanele tale colorate de 12 mm: **A roșu, B negru**, pe diagonală ca la o consolă. Crucea rămâne cu 4 butoane mici 6 × 6.
- **Întrerupătorul** tău rotund e pe spate, sub fantele de aerisire.
- **Coborâtorul** e LM2596-ul tău, prins în picioare pe peretele din dreapta, deasupra amplificatorului (stă pe un raft mic, lipit cu bandă de spumă).
- Amplificatorul s-a mutat mai în spate, în locul coborâtorului mic.

**16 nov, seara:** refăcut după pozele cu rigla. Cotele sunt scoase din poze cu o referință standard din fiecare poză, nu citite de pe riglă (rigla stătea mai jos decât piesele și le mărea):
- **ecranul cu 8 pini:** 57,2 × 34,0 mm (etalon: sticla de 1,8", 34,00 × 45,83). Stă culcat, cu pinii în stânga, între 2 nervuri, prins cu câteva picături de lipici cald. Fără șuruburi, fără cleme;
- **ESP32 cu USB-C:** 53,3 × 28,3 mm (etalon: pasul pinilor, 2,54);
- **difuzoarele:** rama de 45,5 mm, găurile la 36 mm una de alta;
- **întrerupătorul:** marginea de 21,8 mm, deci e cel pentru gaură de 20 mm;
- **butoanele A și B** coborâte și depărtate de ramă: A nu mai intră peste ecran.

Platoul de test le verifică pe toate în 36 de minute. Printează-l primul.

Aspectul e același ca în prezentare (două grile rotunde, ecran cu ramă neagră, cruce, B gri, A portocaliu, „lerna” pe capac), dar carcasa e strânsă în jurul pieselor: **180 × 88 × 76 mm** în loc de 190 × 110 × 90.

![față](out/lerna_fata.png)

| v1 (2 nov) | v2 (10-16 nov) |
|---|---|
| 190 × 110 × 90 mm | 180 × 88 × 76 mm |
| 284 g, 7 h 15 | **~200 g, 5 h 15** (feliat pe 16 nov, fără platoul de test) |
| ESP32-S3, 2 × MAX98357A, USB-C, ecran 2,4" | ESP32 clasic, PAM8610, LM2596, mufă DC 12 V, întrerupător, ecran 1,8" |

v1 e în git (commit aa8ec55), dacă vreodată revii la ecranul de 2,4".

**13 nov:** lățimea a crescut de la 172 la 180 mm. La 172, inelele grilelor ieșeau peste muchia rotunjită a carcasei. Tot atunci am mutat șuruburile capacului și fereastra USB de pe rotunjiri. `build.py` verifică acum automat că tot ce e pe exterior (inele, ramă, butoane, șuruburi, fante, logo, picioare) stă pe partea plată, la cel puțin 1 mm de rotunjire, și că nicio piesă nu iese din carcasă.

## Fișiere

| Fișier | Ce e |
|---|---|
| `out/lerna.3mf` | proiectul Bambu Studio: P2S, PLA, 5 platouri, piesele cu nume și deja întoarse cum se printează |
| `out/stl/*.stl` | fiecare piesă separat, în poziția de print |
| `out/lerna_*.png` | față, spate, interior, piese desfăcute |
| `viewer.html` | vizualizator 3D: `python3 -m http.server 8766` în `cad/`, apoi http://127.0.0.1:8766/viewer.html; butonul „Asamblare pas cu pas” (sau `?view=asamblare`) arată montajul în 11 pași, animat |
| `out/report.json` | verificările: plasă închisă, volume, ciocniri, camerele difuzoarelor |
| `params.py` | toate cotele; cele de verificat pe piesele tale sunt marcate „DE MASURAT” |

Se refac toate cu:

```
uv run --with cadquery --with manifold3d --with matplotlib python build.py
```

## Ordinea de print (P2S, 0,20 mm Standard, Textured PEI, fără suporturi)

| Platou | Filament | Piese | Timp | PLA |
|---|---|---|---|---|
| **5, primul** | crem | **TEST**: felia cu ecranul, felia cu crucea + suportul ei + 4 capace, felia cu microfonul, placa cu găuri (butoane mari, mufa DC, întrerupător), tăvița ESP32, placa difuzorului | 48 min | 21 g |
| 1 | crem | carcasa, cu fața pe pat | 4 h 00 | 151 g |
| 2 | crem | capacul din spate, suportul crucii, 2 inele de grilă | 1 h 02 | 45 g |
| 3 | negru | rama ecranului, 4 butoane de direcție, 4 picioare | 11 min | ~5 g |
| 4 | portocaliu | literele „lerna” | 3 min | ~1 g |

A și B nu se mai printează: sunt butoanele tale.

Timpii sunt din Bambu Studio (feliat din linia de comandă). Fiecare platou are o singură culoare.

### Platoul de test, ce verifici în 10 minute

1. **Ecranul KMR** (`test_ecran`, rama mare cu deschidere): sticla intră în deschidere din spate, cu pinii în stânga privit din față. Placa albastră încape între cele 2 nervuri, sus și jos. Lipiturile pinilor nu calcă pe plastic.
2. **Crucea** (`test_cruce` + `test_suport_cruce` + 4 capace): capacele în găuri din spate, butoanele mici în suport cu picioarele prin fante, suportul prins pe cei 4 stâlpi. Apasă fiecare capac: trebuie să facă **clic** și să revină. Dacă nu face clic, butoanele tale sunt mai joase decât 5 mm. Dacă suportul nu se așază pe stâlpi, sunt mai înalte. Spune-mi cu cât.
3. **Placa cu găuri** (`test_gauri`, cifrele sunt scrise lângă fiecare gaură):
   - **butoanele mari**: 12,0 / 12,3 / **12,6**. În carcasă e 12,6 (aleasă pe 21 nov);
   - **mufa DC**: 8 / 9 / 10 / 11 / 11,2 / **12**. În capac e 12 (aleasă pe 21 nov);
   - **întrerupătorul**: gaura de 20, subțiată la 1,6 mm ca în capac. Trebuie să intre și să se prindă cu clemele.
4. **ESP32** (`test_tavita_esp32`): placa intră între cei 2 pereți fără să forțezi.
5. **Microfonul** (`test_microfon`): când vine MAX9814, capsula rotundă intră în locașul din spatele celor 7 găuri.
6. **Difuzorul** (`test_difuzor`): pune-l cu fața în jos pe placa pătrată. Cele 4 găuri trebuie să cadă exact sub găurile ramei.

Dacă ceva nu se potrivește, îmi spui cu cât (sau îmi trimiți o poză cu rigla lângă), schimb cota în `params.py` și refac totul în 20 de secunde.

## Ce e înăuntru

![interior](out/lerna_interior.png)

- **Camerele difuzoarelor**, stânga și dreapta, închise: câte **212 cm³** de aer. Rezultă Qtc ≈ 0,66 și Fc ≈ 170 Hz, adică bas curat pentru voce.
- **Grilele** au toate găurile deschise (diametru 38 mm, mai mare decât membrana de 33 mm) și inelul lor stă cu 2,7 mm înăuntrul feței plate, departe de muchia rotunjită.
- **Compartimentul din mijloc** (65 mm lățime):
  - ecranul în față, culcat, între 2 nervuri, cu pinii în stânga;
  - butoanele sub el, pe suportul lor;
  - pe podea, **tăvița ESP32** (stânga, cu USB-ul la capac) și **tăvița PAM8610** (dreapta, spre spate);
  - **LM2596** în picioare pe peretele din dreapta, deasupra amplificatorului, pe un raft cu 2 opritoare;
  - corpurile butoanelor A și B intră în spate până la ~30 mm, între ESP32 și amplificator.
- **Microfonul** (MAX9814) stă **sus, în spatele logo-ului**, departe de difuzoare și de firele ecranului: capsula rotundă intră într-un locaș de 10,4 mm sub 7 găuri de 1,2 mm, plăcuța atârnă dedesubt, spre față.
- **Spate:** fereastra USB a ESP32 (programezi fără să desfaci carcasa), mufa DC de 12 V, întrerupătorul și 7 fante de aerisire.

## Ce mai trebuie

| Ce | Câte | Pentru |
|---|---|---|
| [microfon MAX9814 cu reglare automată](https://www.emag.ro/modul-amplificator-max9814-agc-40db-60db-2vpp-2-7v-5-5v-741050522769/pd/DSX5B83BM/) (eMAG, 24,93 lei, livrat de eMAG) | 1 | INMP441 nu mai ajungea săptămâna asta |
| buton mic 6 × 6 × 5 | 4 | crucea (le ai) |
| alimentator 12 V 2 A, mufă 5,5 × 2,1 | 1 | |
| șurub M3 × 12 cap înecat | 8 | capacul din spate |
| șurub M3 × 8 | 8 | difuzoarele |
| șurub M2,5 × 6 | 4 | suportul crucii |
| bandă dublu adezivă cu spumă, 1 mm | puțină | sub ramele difuzoarelor |
| bandă dublu adezivă cu spumă, 3 mm | o bucată 30 × 40 | sub ESP32 |
| bandă dublu adezivă subțire | puțină | PAM8610 în tăviță |
| bandă dublu adezivă cu spumă, 2-3 mm | o bucată 20 × 40 | LM2596 pe perete (spuma trece peste lipiturile de pe spate) |
| bandă de spumă 1,5-2 mm | ~25 cm | muchia din spate a pereților camerelor |
| adeziv CA (secundar) și lipici cald | puțin | rama, inelele, literele, picioarele; microfonul și găurile de fire |

Toate șuruburile se înșurubează direct în PLA, fără inserturi: M3 în găuri de 2,5 mm, M2,5 în găuri de 2,1 mm.

## Asamblare

1. **Față, din exterior:** rama neagră a ecranului (4 știfturi), inelele de grilă, literele „lerna”, picioarele. Câte o picătură de CA.
2. **Butoanele:**
   - crucea: din interior, cele 4 capace negre în găurile lor, comutatoarele în suport (picioarele prin fante), firele lipite pe spate, suportul prins cu 4 × M2,5;
   - A (roșu) și B (negru): din față prin găurile de 12 mm, piulița strânsă din spate. Lipește firele înainte, e mai ușor.
3. **Ecranul KMR:** culcat, cu pinii **în stânga** (privit din față), apăsat din spate până intră sticla în deschidere. Câte 2-3 picături de lipici cald între marginea de sus a plăcii și nervura ei, la fel jos, plus una în fiecare colț. Imaginea se rotește din software dacă iese invers.
4. **Microfonul:** lipește firele înainte. Capsula rotundă a lui MAX9814 în locașul de sub capac, cu fața spre cele 7 găuri, plăcuța spre față. Lipici cald în jurul capsulei (să nu intre în găuri).
5. **Difuzoarele:** spumă de 1 mm pe guler, difuzorul, 4 × M3 × 8. Firele prin fanta ovală de 10 × 16 mm din peretele camerei spre PAM8610, apoi fanta astupată cu lipici cald (camera trebuie să fie închisă).
6. **Podeaua și peretele:**
   - ESP32 întors, cu pinii în sus, pe spuma de 3 mm din tăviță, cu USB-ul spre spate;
   - PAM8610 în tăvița lui;
   - LM2596 **reglat deja la 5,0 V**, cu piesele spre mijloc: marginea de jos pe raft, între cele 2 opritoare, spatele lipit de perete cu spuma de 2-3 mm.
7. **Capacul:**
   - mufa ta DC rotundă din interior, prin gaură, cu șaiba și piulița ei strânse din afară; firele lipite înainte (gaura de 12, aleasă pe placa de test);
   - întrerupătorul apăsat din afară până se prind clemele;
   - bandă de spumă pe muchia din spate a pereților camerelor;
   - capacul prins cu 8 × M3 × 12.

## Legături (ESP32 cu USB-C, 30 de pini)

| Ce | Pin ESP32 | Observații |
|---|---|---|
| Ecran KMR SCL / SDA (pinii 9 / 8) | 18 / 23 | nu SCK / MOSI (11 / 13), aceia sunt ai cardului SD |
| Ecran KMR CS / A0 / RESET (10 / 7 / 6) | 5 / 4 / 22 | A0 e pinul DC |
| Ecran KMR LED+ / LED− (15 / 16) | 3V3 / GND | lumina aprinsă tot timpul |
| Ecran KMR VCC / GND (2 / 1) | VIN (5 V) / GND | are regulator pe placă; NC, SD_CS, SCK, MISO, MOSI rămân nelegați |
| Microfon OUT | 32 | intrare analogică; VDD la 3V3, GND la GND, GAIN și A/R nelegate (60 dB, reglare automată) |
| Sunet stânga / dreapta | 25 / 26 (DAC intern) | spre intrările L și R ale PAM8610, GND comun |
| Sus / jos / stânga | 33 / 19 / 13 | buton spre GND, rezistența de pull-up din ESP32 |
| Dreapta / A / B | 14 / 27 / 16 | buton spre GND, fără rezistențe (pull-up din ESP32); A și B au câte 2 picioare, oricare merge la pin |
| Alimentare | mufa DC + → întrerupător → PAM8610 și IN+ la LM2596; OUT+ de 5 V → pinul VIN al ESP32; minusurile toate împreună | la întrerupătorul cu 3 picioare folosești doar 2 (le găsim cu multimetrul); măsoară 5,0 V la LM2596 înainte să legi ESP32 |

Pinii 2, 12 și 15 rămân liberi intenționat: ESP32 se uită la ei la pornire. Codul de test pentru ecran și butoane: `firmware/lerna_test_ecran`.

## De măsurat pe piesele tale

Cotele de mai jos sunt scoase din pozele tale (16 nov) cu câte un etalon standard. Pot greși cu jumătate de milimetru, de asta există platoul de test:

- **Ecranul KMR-1.8**: placa ~44 × 48 din poze, construit ca înveliș de 54 × 47 (`KMR_*`); dacă îl măsori cu rigla, strâng locașul. Sticla (45,83 × 34,00) e standard la toate ecranele de 1,8".
- **ESP32 cu USB-C**: 53,3 × 28,3 mm, rândurile de pini la 25,4 (`ESP_PCB`).
- **PAM8610**: 30 × 25 mm, după pagina Sigmanortec (`PAM`).
- **Comutatoarele**: înălțimea totală 5 mm (`SW_H`).
- **Difuzoarele (45310, 4 Ω)**: ramă 45,5, găuri la 36,0 una de alta, adâncime ~28 (`SPK_*`).
- **Butoanele A/B**: diametrul piuliței, lungimea din spatele panoului cu tot cu picioare (`PB_*`).
- **Întrerupătorul**: diametrul corpului (gaura e de 20,2), adâncimea (`PWR_*`).
- **LM2596**: 43 × 21, cea mai înaltă piesă ~12 mm (`LM`).
