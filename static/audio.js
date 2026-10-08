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
  const api = {decodePCM, encodePCM, Playback};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SaathiAudio = api;
})(globalThis);
