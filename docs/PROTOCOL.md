# Protocolul terminal ↔ server

Același protocol îl folosesc simulatorul de pe laptop și, mai târziu, terminalul cu ESP32-S3. Dacă un mesaj nu e aici, nu există.

Conexiune: `ws://<server>:8787/ws/device`. Mesajele text sunt JSON cu câmpul `t` (tipul). Mesajele binare sunt audio.

## 1. De la terminal la server

| `t` | Câmpuri | Când |
|---|---|---|
| `hello` | `device` (`sim` sau `esp32`), `fw`, `screen` `[320,240]` | imediat după conectare |
| `ptt` | `state`: `down` / `up` | butonul A apăsat / eliberat. Între `down` și `up` vin cadre audio binare |
| (binar) | PCM16 little-endian, mono, **16 000 Hz** | doar cât A e apăsat |
| `btn` | `id`: `up`, `down`, `left`, `right`, `A`, `B`; `action`: `press` | orice buton, în afară de ținerea lui A |
| `music_state` | `state`: `playing` / `ended` / `error` | piesa a pornit, s-a terminat sau nu s-a putut reda (la eroare: întâi preview-ul de 30 s, apoi piesa următoare, iar după 3 eșecuri la rând muzica se oprește) |
| `text` | `text` | doar pentru teste și demo: o replică scrisă în loc de vorbită |

Butoanele: **A ținut** = vorbești. **Sus/jos** = volum mai tare / mai încet (local, cu bară pe ecran; pe un card de explicație derulează textul). **B** = oprește vorbitul sau muzica, înapoi la față. **Dreapta** = întrebarea următoare în timpul ascultării. **Stânga/dreapta** = piesa anterioară / următoare când merge muzica.

## 2. De la server la terminal

| `t` | Câmpuri | Ce face terminalul |
|---|---|---|
| `screen` | `view` + câmpurile ecranului (secțiunea 3); `with_voice: true` la textul unei replici | desenează ecranul. Cu `with_voice`, abia când începe să se audă replica următoare; fără, după ce s-a terminat vocea pusă deja în coadă. Așa, pe ecran e mereu exact ce se aude |
| `subtitle` | `text` | ce spune acum, ca bandă jos peste un ecran care rămâne (card, timer, muzică); apare odată cu vocea replicii |
| `heard` | `text` | ce a înțeles serverul din ce ai spus (pentru afișaj de test) |
| `audio_begin` | `id`, `rate` (24 000), `channels` (1), `format` `pcm16` | pregătește redarea vocii |
| (binar) | PCM16 LE mono la `rate` | redă pe ambele difuzoare, în ordine |
| `audio_end` | `id` | după ultimul cadru al replicii |
| `audio_stop` | | oprește imediat vocea (elevul a apăsat B sau A) |
| `music` | `action`: `play` (+ `url` = `/api/music/stream/<token>.mp3`, piesa întreagă descărcată de server în timp ce cântă, `title`, `artist`, `cover`), `pause`, `resume`, `stop`, `duck` (cât vorbește elevul), `unduck` | muzica e separată de voce; vocea o acoperă (volumul muzicii scade la 20% cât vorbește) |
| `sound` | `id`: `chime`, `done`, `alert` | sunet scurt din memoria terminalului |
| `alarm` | `action`: `start` / `stop` | soneria alarmei: bipuri repetate până la `stop`; orice buton o oprește pe loc (▶ = încă 9 minute, decide serverul) |
| `status` | `next_alarm` (ex. `mâine 8:00`, gol = nicio alarmă) | ce arată ceasul din repaus sub oră; vine la conectare, la fiecare minut și când se schimbă alarmele |
| `volume` | `level` 0-100 | volumul general |

## 3. Ecranele (`screen.view`)

Textele (`text`, `title`, `body`) pot avea formule: `_{a}` se desenează ca indice (log_{a} b), `^{c}` ca exponent (a^{c}); restul sunt simboluri Unicode (√, ·, ≤, Δ). Vocea le citește deja în cuvinte.

Ecran 320 × 240, orizontal. Text minim 14 px.

| `view` | Câmpuri |
|---|---|
| `face` | `mood`: `happy`, `neutral`, `curious`, `sleepy`, `proud`, `calm` |
| `listen` | (fără) |
| `think` | (fără) |
| `talk` | `text`: subtitrarea, maximum ~90 de caractere |
| `card` | `title`, `body`, `footer` (opțional), `kind`: `question`, `result` (+ `verdict`: `corect`, `partial`, `gresit`), `explain` (text care crește propoziție cu propoziție; sus/jos îl derulează), `info`, `formula`, `help` |
| `timer` | `label`, `ends_at` (ms epoch), `total` (secunde). Terminalul numără singur; serverul ține timpul și, la final, trimite `sound` + o replică |
| `music` | `title`, `artist`, `cover` (URL), `source` |
| `list` | `title`, `items`: `[{text, sub, done}]` |

## 4. API HTTP (aplicația de pe telefon)

| Metodă | Cale | Rol |
|---|---|---|
| `POST` | `/api/lessons` | multipart `photo` (1-4 fișiere) → lecție JSON |
| `GET` | `/api/lessons` | lista lecțiilor |
| `GET` | `/api/lessons/{id}` | o lecție |
| `DELETE` | `/api/lessons/{id}` | șterge |
| `GET` | `/api/planner` | agenda |
| `POST` | `/api/planner` | `{title, subject, due, kind}` |
| `PATCH` | `/api/planner/{id}` | `{done}` |
| `GET` | `/api/profile` | ce știe terminalul despre elev |
| `DELETE` | `/api/profile/{id}` | elevul șterge o informație |
| `GET` | `/api/moods` | jurnalul de stare |
| `GET` | `/api/voices` | vocile disponibile |
| `POST` | `/api/voices/sample` | `{voice, text}` → audio MP3 |
| `POST` | `/api/settings` | `{voice}` |

### Ceasul și alarma

- **Ceasul din repaus** e desenat de terminal, nu de server: după 20 s pe fața lui Lerna, fără voce, alarmă sau buton, ecranul devine ceas (ora mare, ziua, data și următoarea alarmă din `status`). Orice mesaj `screen`, buton sau A îl trezește.
- **`alarm`** (ecran): `time` (ex. `8:00`), `label`, `footer`. Pulsează cât sună.

