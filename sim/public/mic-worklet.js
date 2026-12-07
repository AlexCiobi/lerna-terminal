// Collects microphone samples and posts 16 kHz PCM16 chunks (~100 ms) to the page.
// The page runs this in a 16 kHz AudioContext, so the browser does the resampling properly (ratio 1).
class MicCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.pos = 0;
    this.out = [];
  }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    let level = 0;
    for (let i = 0; i < ch.length; i++) level = Math.max(level, Math.abs(ch[i]));
    // naive decimation with averaging
    while (this.pos < ch.length) {
      const a = Math.floor(this.pos), b = Math.min(ch.length - 1, Math.floor(this.pos + this.ratio));
      let sum = 0, n = 0;
      for (let i = a; i <= b; i++) { sum += ch[i]; n++; }
      const v = Math.max(-1, Math.min(1, sum / n));
      this.out.push(v < 0 ? v * 0x8000 : v * 0x7fff);
      this.pos += this.ratio;
    }
    this.pos -= ch.length;
    if (this.out.length >= 1600) {
      const pcm = new Int16Array(this.out);
      this.out = [];
      this.port.postMessage({ pcm: pcm.buffer, level }, [pcm.buffer]);
    } else {
      this.port.postMessage({ level });
    }
    return true;
  }
}
registerProcessor("mic-capture", MicCapture);
