// Tipurile pentru sah si voce, intr-un .h ca Arduino sa le vada inainte de prototipurile generate
#pragma once
#include <stdint.h>

struct Mv { int8_t f, t, pr, fl; };            // de unde, unde, promovare, fl: 1 en passant, 2 rocada, 4 pion doi pasi
struct Undo { int8_t cap, capSq, cast, ep; };  // ce trebuie pus la loc
struct Problema { const char *fen; uint8_t n; const char *titlu; const char *idee; };

// Pentru legatura cu serverul (voce.ino)
#include <Arduino.h>
struct Seg { String json; int32_t dur; int16_t lung; int8_t tip; };   // tip: 0 ecran simplu, 1 ecran/subtitlu cu voce, 2 audio_begin, 3 audio_end (dur ms)
struct Gl { uint8_t c, mark; int8_t dy; };                 // un caracter de desenat: litera (cp437), semn (1 caciula ă, 2 ^, 3 virgula), sus/jos
