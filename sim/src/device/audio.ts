import { API } from "../api";

// The terminal's audio: microphone (16 kHz PCM16 up), voice playback (PCM16 down),
// music (a separate player that ducks under the voice) and short UI sounds.

export class TerminalAudio {
  ctx: AudioContext | null = null;
  private voiceOut!: GainNode;
  analyser!: AnalyserNode;
  private nextTime = 0;
  private sources: AudioBufferSourceNode[] = [];
  private micNode: AudioWorkletNode | null = null;
  private recording = false;
  private ducked = false;
  music = new Audio();
  musicVolume = 0.8;
  micLevel = 0;
  private micAnalyser: AnalyserNode | null = null;
  onPcm: (pcm: ArrayBuffer) => void = () => {};
  onMusicState: (state: "playing" | "ended" | "error") => void = () => {};
  musicLoading = false;

  constructor() {
    this.music.preload = "auto";
    this.music.addEventListener("ended", () => this.onMusicState("ended"));
    // only a real failure of the song that should be playing counts (not a src we just replaced)
    this.music.addEventListener("error", () => this.music.getAttribute("src") && this.onMusicState("error"));
    this.music.addEventListener("playing", () => {
      this.musicLoading = false;
      this.onMusicState("playing");
    });
  }

  /** Must run after a user gesture (browser autoplay rules). Without `mic`, only the speakers (recorded demos). */
  async init(mic = true): Promise<void> {
    if (this.ctx) {
      if (this.ctx.state === "suspended") await this.ctx.resume();
      if (!mic || this.micNode || this.micError) return;
    }
    if (!this.ctx) this.initOutput();
    if (!mic) return;
    await this.initMic();
  }

  private initOutput() {
    const ctx = new AudioContext();
    this.ctx = ctx;
    this.voiceOut = ctx.createGain();
    this.analyser = ctx.createAnalyser();
    this.analyser.fftSize = 512;
    this.voiceOut.connect(this.analyser);
    this.analyser.connect(ctx.destination);
  }

  private async initMic() {
    try {
      // A separate 16 kHz context for the microphone: Chrome resamples it with a proper filter,
      // which Whisper hears much better than a naive decimation.
      const micCtx = new AudioContext({ sampleRate: 16000 });
      await micCtx.audioWorklet.addModule("/mic-worklet.js");
      const stream = await navigator.mediaDevices.getUserMedia({
        // no browser processing on the voice: echo cancellation dulled his consonants by ~10 dB in Chrome
        // (worse with a Meet call open), noise suppression smears them. Nothing plays while A is held anyway:
        // Lerna stops talking and the music drops to 5%.
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 },
      });
      const src = micCtx.createMediaStreamSource(stream);
      this.micNode = new AudioWorkletNode(micCtx, "mic-capture");
      this.micNode.port.onmessage = (e) => {
        this.micLevel = e.data.level ?? 0;
        if (!e.data.pcm) return;
        if (this.recording) this.onPcm(e.data.pcm);
        else {
          // the last 300 ms before A is pressed, so the first syllable is not lost
          this.preroll.push(e.data.pcm);
          if (this.preroll.length > 3) this.preroll.shift();
        }
      };
      src.connect(this.micNode);
      // the spectrum of the voice, for the bars of the listening screen
      this.micAnalyser = micCtx.createAnalyser();
      this.micAnalyser.fftSize = 256; // 128 bands of 62.5 Hz at 16 kHz
      this.micAnalyser.smoothingTimeConstant = 0.55;
      this.micAnalyser.minDecibels = -85;
      this.micAnalyser.maxDecibels = -20;
      src.connect(this.micAnalyser);
    } catch (e) {
      // no microphone (or permission refused): the terminal still speaks and takes typed text
      this.micError = String((e as Error).message || e);
    }
  }

  micError = "";

  /** Fills `out` (128 bands, 0-255) with the microphone spectrum; false when there is no microphone. */
  micSpectrum(out: Uint8Array): boolean {
    if (this.clipAnalyser && this.clip && !this.clip.paused) {
      this.clipAnalyser.getByteFrequencyData(out);
      return true;
    }
    if (!this.micAnalyser) return false;
    this.micAnalyser.getByteFrequencyData(out);
    return true;
  }

  private preroll: ArrayBuffer[] = [];

  // A recorded voice played back as if it came from the microphone (the recorded demo)
  private clip: HTMLAudioElement | null = null;
  private clipAnalyser: AnalyserNode | null = null;

  playClip(url: string) {
    const ctx = this.ctx;
    if (!ctx) return;
    this.stopClip();
    const el = new Audio(url);
    el.crossOrigin = "anonymous";
    const src = ctx.createMediaElementSource(el);
    const an = ctx.createAnalyser();
    an.fftSize = 256;
    src.connect(an);
    an.connect(ctx.destination);
    this.clip = el;
    this.clipAnalyser = an;
    el.play().catch(() => {});
  }

  stopClip() {
    this.clip?.pause();
    this.clip = null;
    this.clipAnalyser = null;
  }

  /** Decoded recorded voice (any format the browser reads) as PCM16 at the context rate, for playPcm. */
  async decodePcm(url: string): Promise<[ArrayBuffer, number]> {
    const ctx = this.ctx!;
    const buf = await ctx.decodeAudioData(await (await fetch(url)).arrayBuffer());
    const f = buf.getChannelData(0);
    const out = new Int16Array(f.length);
    for (let i = 0; i < f.length; i++) out[i] = Math.max(-32768, Math.min(32767, Math.round(f[i] * 0x8000)));
    return [out.buffer, buf.sampleRate];
  }

  startRecording() {
    for (const pcm of this.preroll) this.onPcm(pcm);
    this.preroll = [];
    this.recording = true;
    this.applyVolume(); // music almost off at once, before the server hears about it, so the mic gets the voice
  }

  /** Keeps recording 350 ms after A is released (people let go while saying the last word). */
  stopRecording(): Promise<void> {
    return new Promise((done) =>
      setTimeout(() => {
        this.recording = false;
        this.applyVolume();
        done();
      }, 350),
    );
  }

  /** Seconds of voice still queued (0 when silent). */
  get queuedSeconds(): number {
    return this.ctx && this.sources.length ? Math.max(0, this.nextTime - this.ctx.currentTime) : 0;
  }

  /** Queue one chunk of PCM16 mono voice; it plays right after the previous one. Returns seconds until it is heard. */
  playPcm(buf: ArrayBuffer, rate: number): number {
    const ctx = this.ctx;
    if (!ctx) return 0;
    const pcm = new Int16Array(buf);
    if (!pcm.length) return 0;
    const audio = ctx.createBuffer(1, pcm.length, rate);
    const ch = audio.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 0x8000;
    const src = ctx.createBufferSource();
    src.buffer = audio;
    src.connect(this.voiceOut);
    const start = Math.max(ctx.currentTime + 0.04, this.nextTime);
    src.start(start);
    this.nextTime = start + audio.duration;
    this.sources.push(src);
    const wait = start - ctx.currentTime;
    src.onended = () => {
      this.sources = this.sources.filter((s) => s !== src);
      if (!this.sources.length) this.unduck();
    };
    this.duck();
    return wait;
  }

  stopVoice() {
    for (const s of this.sources) {
      try {
        s.stop();
      } catch {
        /* already stopped */
      }
    }
    this.sources = [];
    this.nextTime = 0;
    this.unduck();
  }

  get speaking(): boolean {
    return this.sources.length > 0;
  }

  /** 0..1 loudness of the voice right now, for the speaker animation. */
  voiceLevel(): number {
    if (!this.ctx || !this.sources.length) return 0;
    const data = new Uint8Array(this.analyser.fftSize);
    this.analyser.getByteTimeDomainData(data);
    let peak = 0;
    for (const v of data) peak = Math.max(peak, Math.abs(v - 128));
    return Math.min(1, peak / 90);
  }

  // Music

  playMusic(url: string) {
    this.musicLoading = true;
    this.music.src = url.startsWith("/") ? API + url : url; // the server's own stream, or a preview elsewhere
    this.ducked = this.speaking;
    this.applyVolume();
    this.music.play().catch((e: DOMException) => {
      // AbortError = a newer song replaced this one before it started: not a failure
      if (e.name !== "AbortError") this.onMusicState("error");
    });
  }

  pauseMusic() {
    this.music.pause();
  }

  resumeMusic() {
    this.music.play().catch(() => {});
  }

  stopMusic() {
    this.music.pause();
    this.music.removeAttribute("src");
    this.music.load();
  }

  duck() {
    this.ducked = true;
    this.applyVolume();
  }

  unduck() {
    this.ducked = false;
    this.applyVolume();
  }

  /** Music level: 5% while A is held, 20% under Lerna's voice, full otherwise. */
  private applyVolume() {
    this.music.volume = (this.recording ? 0.05 : this.ducked ? 0.2 : 1) * this.musicVolume;
  }

  setVolume(v: number) {
    this.musicVolume = Math.max(0, Math.min(1, v));
    this.voiceOut && (this.voiceOut.gain.value = 0.4 + this.musicVolume * 0.8);
    this.unduck();
  }

  // UI sounds, synthesized so the terminal needs no files

  private alarmLoop = 0;

  /** The alarm (and a finished timer): four quick beeps every second until stopped; the server pauses the music. */
  alarmStart() {
    this.alarmStop();
    const started = Date.now();
    const ring = () => {
      const ctx = this.ctx;
      if (!ctx) return;
      // starts softer and gets louder over 30 s, like a phone alarm: he may be in another room
      const loud = (0.08 + this.musicVolume * 0.12) * Math.min(1, 0.45 + (Date.now() - started) / 30_000 * 0.55) * 1.6;
      for (let i = 0; i < 4; i++) {
        const o = ctx.createOscillator();
        const g = ctx.createGain();
        o.type = "square";
        o.frequency.value = 1760;
        const t = ctx.currentTime + i * 0.14;
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(loud, t + 0.01);
        g.gain.setValueAtTime(loud, t + 0.08);
        g.gain.linearRampToValueAtTime(0, t + 0.1);
        o.connect(g).connect(ctx.destination);
        o.start(t);
        o.stop(t + 0.12);
      }
    };
    ring();
    this.alarmLoop = window.setInterval(ring, 1000);
  }

  alarmStop() {
    window.clearInterval(this.alarmLoop);
    this.alarmLoop = 0;
  }

  get ringing(): boolean {
    return this.alarmLoop !== 0;
  }

  sound(id: string) {
    const ctx = this.ctx;
    if (!ctx) return;
    const notes = id === "done" ? [523.25, 659.25, 783.99] : id === "alert" ? [880, 660] : [659.25, 987.77];
    notes.forEach((f, i) => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = "sine";
      o.frequency.value = f;
      const t = ctx.currentTime + i * 0.12;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(0.18, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.35);
      o.connect(g).connect(ctx.destination);
      o.start(t);
      o.stop(t + 0.4);
    });
  }
}
