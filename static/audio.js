/* PCM conversion and scheduled playback; shared by the UI and Node tests. */
(function (root) {
  'use strict';
  function decodePCM(base64) {
    const binary = atob(base64);
    if (!binary.length || binary.length % 2) throw new Error('Invalid Gemini audio packet.');
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0));
    const view = new DataView(bytes.buffer);
    const result = new Float32Array(bytes.length / 2);
    for (let i = 0; i < result.length; i++) result[i] = view.getInt16(i * 2, true) / 32768;
    return result;
  }
  function encodePCM(buffer) {
    let binary = '';
    for (const byte of new Uint8Array(buffer)) binary += String.fromCharCode(byte);
    return btoa(binary);
  }
  class Playback {
    constructor(context, onState) { this.context = context; this.onState = onState; this.sources = new Set(); this.nextTime = 0; }
    play(encoded, mimeType) {
      if (!/^audio\/pcm(?:;|$)/.test(mimeType)) return;
      const rate = Number(/rate=(\d+)/.exec(mimeType)?.[1] || 24000);
      if (rate !== 24000) throw new Error('Unexpected Gemini audio sample rate.');
      const samples = decodePCM(encoded);
      const buffer = this.context.createBuffer(1, samples.length, rate);
      buffer.copyToChannel(samples, 0);
      const time = Math.max(this.context.currentTime + 0.03, this.nextTime);
      if (time - this.context.currentTime > 30) throw new Error('Audio playback fell behind. Please restart the conversation.');
      const source = this.context.createBufferSource();
      source.buffer = buffer;
      source.connect(this.context.destination);
      this.sources.add(source);
      source.onended = () => { this.sources.delete(source); source.disconnect(); if (!this.sources.size) this.onState(false); };
      this.nextTime = time + buffer.duration;
      source.start(time);
      this.onState(true);
    }
    clear() {
      for (const source of this.sources) { source.onended = null; try { source.stop(); } catch {} source.disconnect(); }
      this.sources.clear();
      this.nextTime = 0;
      this.onState(false);
    }
  }
  // An energy gate is a local responsiveness aid, not speech recognition or
  // confirmation evidence. Retain 100 ms before speech to protect first syllables.
  class CaptureGate {
    constructor({onAudio, onStart, onEnd}) {
      Object.assign(this, {onAudio, onStart, onEnd});
      this.reset();
    }
    reset() { this.active = false; this.preRoll = []; this.voicedMs = 0; this.silenceMs = 0; this.lastSpeechAt = null; }
    feed(buffer, now = Date.now()) {
      const pcm = new DataView(buffer);
      let energy = 0;
      for (let i = 0; i < pcm.byteLength; i += 2) energy += pcm.getInt16(i, true) ** 2;
      const voiced = Math.sqrt(energy / (pcm.byteLength / 2)) >= 400;
      const duration = pcm.byteLength / 32;
      if (voiced) this.lastSpeechAt = now;
      if (!this.active) {
        this.preRoll.push(buffer);
        while (this.preRoll.length > 5) this.preRoll.shift();
        this.voicedMs = voiced ? this.voicedMs + duration : 0;
        if (this.voicedMs < 40) return;
        this.active = true;
        this.silenceMs = 0;
        this.onStart(now);
        for (const packet of this.preRoll) this.onAudio(packet);
        this.preRoll = [];
        return;
      }
      this.onAudio(buffer);
      this.silenceMs = voiced ? 0 : this.silenceMs + duration;
      if (this.silenceMs >= 460) this.finish();
    }
    finish() {
      if (!this.active) return false;
      const lastSpeechAt = this.lastSpeechAt;
      this.reset();
      this.onEnd(lastSpeechAt);
      return true;
    }
  }
  const api = {decodePCM, encodePCM, Playback, CaptureGate};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SaathiAudio = api;
})(globalThis);
