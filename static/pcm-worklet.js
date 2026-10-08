/* Resample the device's native rate to 16 kHz, little-endian PCM, in 100 ms packets. */
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.reset();
    this.port.onmessage = () => this.reset();
  }
  reset() {
    this.phase = 0;
    this.sum = 0;
    this.index = 0;
    this.buffer = new ArrayBuffer(3200);
    this.view = new DataView(this.buffer);
  }
  process(inputs, outputs) {
    for (const channel of outputs[0] || []) channel.fill(0);
    const input = inputs[0]?.[0];
    if (!input) return true;
    for (const sample of input) {
      let left = 1;
      while (left > 1e-9) {
        const weight = Math.min(left, this.ratio - this.phase);
        this.sum += sample * weight;
        this.phase += weight;
        left -= weight;
        if (this.phase >= this.ratio - 1e-9) {
          const value = Math.max(-1, Math.min(1, this.sum / this.ratio));
          this.view.setInt16(this.index * 2, Math.round(value * (value < 0 ? 32768 : 32767)), true);
          this.index++;
          this.sum = 0;
          this.phase = 0;
          if (this.index === 1600) {
            this.port.postMessage(this.buffer, [this.buffer]);
            this.index = 0;
            this.buffer = new ArrayBuffer(3200);
            this.view = new DataView(this.buffer);
          }
        }
      }
    }
    return true;
  }
}
registerProcessor('pcm-capture', PcmCapture);
