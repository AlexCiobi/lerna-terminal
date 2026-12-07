# Hardware: terminalul Lerna

> **10 noiembrie 2026: prototipul se construiește pe alte piese** (ESP32 clasic DOIT, ecran KMR-1.8, PAM8610, alimentator 12 V). Piesele, legăturile și carcasa v2 sunt în `cad/README.md`. Restul acestui fișier descrie varianta v1 (ESP32-S3, ecran 2,4") și rămâne ca referință.


Stare: proiect pe hârtie și model 3D (`/model` în simulator). Se construiește după 9 noiembrie, pentru finala de pe 5 decembrie. Pornește din mini-terminal (`~/Documents/mini-terminal`): pinii, amplificatoarele, difuzoarele și alimentarea sunt proiectate acolo și verificate pe fișele tehnice (încă nu pe o placă asamblată).

## 1. Ce se schimbă față de mini-terminal

| Mini-terminal | Lerna | De ce |
|---|---|---|
| ecran 1,8" (160 × 128) | **ecran 2,4" (320 × 240), Waveshare 2.4inch LCD Module, ILI9341** | text lizibil pentru întrebări și subtitrări |
| fără microfon | **microfon I2S INMP441** | vorbitul cu Lerna |
| a doua placă ESP32 pentru Bluetooth | **scoasă** | muzica vine prin Wi-Fi, o singură placă, mai ieftin |
| ceas, vreme, notificări | **client subțire pentru serverul AI** (protocolul din `PROTOCOL.md`) | creierul rulează pe calculator, terminalul ascultă, arată și vorbește |

Rămân la fel: placa Waveshare ESP32-S3-DEV-KIT-N8R8, 2 × DFRobot DFR0954 (MAX98357A), 2 × Dayton DMA45-8 în camere închise, intrarea USB-C Soldered 333011, cele 6 butoane tactile 6 × 6 mm (4 de direcție, puse în romb, + A și B, unul lângă altul pe același rând), carcasa printată fără suporturi.

## 2. Schema bloc

```
 USB-C 5 V ──> placa de bază ──┬──> ESP32-S3 (Wi-Fi)
                                ├──> 2 × MAX98357A ──> 2 × difuzor 45 mm (stânga, dreapta)
                                └──> ecran 2,4" (3,3 V de pe placa S3)

 ESP32-S3:
   SPI  ──> ecran ILI9341 320 × 240
   I2S0 ──> amplificatoare (vocea Lernei + muzica, stereo)
   I2S1 <── microfon INMP441 (16 kHz, cât e ținut A)
   GPIO <── 4 butoane de direcție + A + B
   Wi-Fi <──> serverul AI (WebSocket: audio în sus, ecran + voce + muzică în jos)
```

## 3. Pini (ESP32-S3-DEV-KIT-N8R8)

Pinii ecranului, ai amplificatoarelor și ai butoanelor sunt cei din mini-terminal, verificați acolo cu `hardware/tools/check_pins.py` (`firmware/components/board/include/board_pins.h`). Microfonul ia pinii eliberați de placa Bluetooth.

| Funcție | GPIO |
|---|---|
| Ecran: CS, MOSI, SCLK, DC, RST, lumină | 10, 11, 12, 13, 14, 18 |
| Amplificatoare (I2S0): BCLK, WS, DOUT | 15, 16, 17 |
| Microfon (I2S1): SCK, WS, SD | 4, 5, 6 (L/R la GND = canalul stâng) |
| Butoane: sus, jos, stânga, dreapta, A, B | 1, 2, 42, 41, 40, 39 |
| LED de stare WS2812B (pe placă) | 38 |
| Rezervă (senzor de lumină) | 7 |

## 4. Lista de piese

Prețurile marcate „verificat” sunt din BOM-ul mini-terminalului (3 octombrie 2026). Cele marcate „estimare” se verifică la comandă.

| Piesă | Model | Buc. | Lei | Sursă |
|---|---|---|---|---|
| Placa principală | Waveshare ESP32-S3-DEV-KIT-N8R8 | 1 | 66,81 | verificat, Botland |
| Ecran 2,4" | Waveshare 2.4inch LCD Module (ILI9341, 240 × 320, modul 70,5 × 43,3 mm) | 1 | ~75 | estimare |
| Microfon | INMP441 I2S | 1 | ~20 | estimare, Sigmanortec |
| Amplificator | DFRobot DFR0954 (MAX98357A) | 2 | 69,48 | verificat, Botland |
| Difuzor | Dayton Audio DMA45-8 | 2 | 156,60 | verificat, Soundimports |
| Intrare USB-C | Soldered 333011 | 1 | 9,89 | verificat, BerryBase |
| Butoane, plăci de test, barete, șuruburi, inserturi, fire, picioare | vezi BOM mini-terminal, M1-M18 | - | ~190 | parțial verificat |
| Filament | PLA, ~250 g | - | ~30 | estimare |
| **Total prototip** | | | **~620** | |

În serie (estimare, 500 de bucăți): PCB propriu în locul plăcilor de dezvoltare, difuzoare mai ieftine de 40 mm și carcasă injectată sau printată în serie: **~180-250 lei pe bucată**.

## 5. Carcasa

Modelul de printat e în `cad/` (CadQuery): `cad/out/lerna.3mf` pentru Bambu Studio și `cad/out/stl/`. Detalii, șuruburi și pașii de asamblare în `cad/README.md`.

- 190 × 110 × 90 mm (cu rotunjirile de 5 mm), fața înclinată la 15° spre spate, cu ecranul la nivelul ochilor când stai la birou.
- Două camere închise pentru difuzoare, câte 319 cm³ de aer.
- Trei găuri de microfon deasupra ecranului, departe de difuzoare, pentru ecou mai mic.
- **Fără cameră video**, din principiu: nimic nu te filmează.
- 18 piese printate în 4 culori, fără suporturi, cam 7 h 15 min și 284 g PLA pe P2S.

## 6. Firmware (Etapa II)

Clientul ESP32 face doar ce face simulatorul: trimite sunetul cât e ținut A, redă vocea și muzica, desenează ecranele din `PROTOCOL.md` cu LVGL. Componentele `display`, `audio`, `input`, `net` și `store` din mini-terminal se refolosesc. Nou: `ws_client` (WebSocket) și `mic` (I2S1).
