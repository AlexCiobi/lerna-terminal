# Lerna: the AI study terminal for students

> 🏆 **Grand Prize, HSIC 2026. 1st place out of 449 teams.**
> We won the national final at Universitatea Româno-Americană, Bucharest, on 5 December 2026, with a live demo of the real device in front of the jury.

Lerna is a desk terminal for high-school students: a screen, two stereo speakers, a microphone, a D-pad and two buttons. You hold **A** and talk. It learns from photos of your lessons, quizzes you out loud, keeps your agenda, alarms and timers, plays music, and has a few games for breaks. No phone on the desk, no social feed.

It is a real, working device: we designed the case, printed it, wired it, wrote the firmware, the AI server and the apps. Everything below is photos and videos of the actual terminal, not renders.

<p align="center">
  <img src="media/video/lerna-voice-demo.gif" width="560" alt="Lerna answering a spoken question on the real terminal">
</p>

**Videos (real device):**
[voice Q&A demo](media/video/lerna-voice-demo.mp4) ·
[boot](media/video/lerna-boot.mp4) ·
[screens](media/video/lerna-screen.mp4) ·
[chess on the terminal](media/video/lerna-chess.mp4)

## The device

| | | |
|---|---|---|
| ![front](media/photos/terminal-front.jpg) | ![angle](media/photos/terminal-angle.jpg) | ![menu](media/photos/menu-screen.jpg) |
| ![chess](media/photos/chess-on-device.jpg) | ![AI answer](media/photos/ai-answer-on-screen.jpg) | ![back](media/photos/back-panel.jpg) |
| ![top](media/photos/top.jpg) | ![bottom](media/photos/bottom.jpg) | ![keychain](media/photos/keychain.jpg) |

## How we built it

| | | |
|---|---|---|
| ![case and mic](media/photos/build-case-mic.jpg) | ![speaker chamber](media/photos/build-speaker-chamber.jpg) | ![inside](media/photos/build-inside.jpg) |
| ![power wiring](media/photos/build-wiring-power.jpg) | ![ESP32 wiring](media/photos/build-wiring-esp32.jpg) | ![boot](media/video/lerna-boot.gif) |

## What is inside

**Hardware**
- ESP32, 1.8" ST7735 colour display, INMP441-class microphone, 2 speakers on a PAM8610 amplifier, 12 V input with an LM2596 buck to 5 V
- Case designed in code (CadQuery, `cad/`): 18 printed parts, 180 x 88 x 76 mm, printed on a Bambu P2S with no supports; STL + 3MF included

**Firmware** (`firmware/lerna_terminal`, Arduino C++)
- Push-to-talk: 16 kHz audio streamed over WebSocket while A is held
- Audio out straight to the ESP32 DAC from a hardware timer; a task on core 0 mixes the AI voice with music and ducks the music while Lerna talks
- Network on its own task (Wi-Fi, WebSocket, HTTP music) so the UI loop never freezes; automatic reconnect and hotspot priority
- UTF-8 text with Romanian diacritics, screen themes matching the app
- Games: chess (own move generator, perft-tested), voice-controlled Flappy, quiz, snake, reaction test

**AI server** (`server/`, Python FastAPI)
- Agent with tools: lessons from photos, oral quizzes, agenda, alarms, timers, reminders, music
- Local LLM (Ollama on an RTX 3090 at home, reached over Tailscale), so student data stays on our own hardware
- Streaming speech-to-text and text-to-speech, screen updates synced with the voice
- Guards for real-world LLM problems: repetition loops, the model narrating its own plan, formulas turned into readable text on screen and spoken words in Romanian

**Apps** (`sim/`, Vite + React)
- A browser simulator of the terminal that speaks the exact same WebSocket protocol as the ESP32 (`docs/PROTOCOL.md`)
- A phone app for lessons, agenda, alarms and progress

## Repository

```
firmware/   ESP32 firmware and hardware test sketches
server/     AI agent server (FastAPI)
sim/        terminal simulator + phone app (React)
cad/        parametric case (CadQuery), STL/3MF, assembly maps
docs/       protocol and hardware notes
media/      real photos and videos of the device
```

This is a public snapshot of the project. Day-to-day development happens in a private repository. Settings such as model and speech server addresses are read from environment variables (`LLM_URL`, `SPEECH_URL`, see `server/app/config.py`); Wi-Fi credentials go in a `secrets.h` that is not included.

Built by Team Lerna, Bucharest, 2026.
