const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const audio = require('../static/audio.js');
const source = fs.readFileSync(path.join(__dirname, '../static/voice.js'), 'utf8');
const tick = () => new Promise(setImmediate);

test('capture gate preserves first syllables, flushes silence, and resumes for the next turn', () => {
  const sent = [], starts = [], ends = [];
  const gate = new audio.CaptureGate({onAudio: (packet) => sent.push(packet), onStart: (at) => starts.push(at), onEnd: (at) => ends.push(at)});
  const quiet = new ArrayBuffer(640), speech = new Int16Array(320).fill(2000).buffer;
  for (let i = 0; i < 100; i++) gate.feed(quiet, i * 20);
  assert.equal(sent.length, 0);
  gate.feed(speech, 2000);
  gate.feed(speech, 2020);
  assert.equal(starts.length, 1);
  assert.equal(sent.length, 5);
  assert.equal(sent.at(-2), speech);
  assert.equal(sent.at(-1), speech);
  for (let i = 0; i < 23; i++) gate.feed(quiet, 2040 + i * 20);
  assert.deepEqual(ends, [2020]);
  const count = sent.length;
  for (let i = 0; i < 20; i++) gate.feed(quiet, 2500 + i * 20);
  assert.equal(sent.length, count);
  gate.feed(speech, 3000); gate.feed(speech, 3020);
  assert.equal(starts.length, 2);
  assert.equal(gate.finish(), true);
  assert.equal(gate.finish(), false);
  assert.deepEqual(ends, [2020, 3020]);
});

class Element {
  constructor() { this.hidden = false; this.disabled = false; this.textContent = ''; this.dataset = {}; this.listeners = {}; this.children = []; this.attributes = {}; }
  addEventListener(name, handler) { this.listeners[name] = handler; }
  append(...items) { this.children.push(...items); }
  setAttribute(name, value) { this.attributes[name] = value; }
  querySelectorAll() { return this.children.filter((item) => item.className?.includes('transcript-row')); }
  remove() { this.removed = true; }
}

async function harness(options = {}) {
  const elements = new Map();
  const el = (id) => { if (!elements.has(id)) elements.set(id, new Element()); return elements.get(id); };
  const tracks = [{enabled: true, stop() { this.stopped = true; }}];
  const stream = {getTracks: () => tracks, getAudioTracks: () => tracks};
  const sockets = [], contexts = [], worklets = [], rendered = [];
  let micRequests = 0;
  const node = () => ({gain: {value: 1}, connect() {}, disconnect() { this.disconnected = true; }});
  class Context {
    constructor() { this.state = 'running'; this.destination = {}; this.currentTime = 0; this.audioWorklet = {addModule: async () => {}}; this.sources = []; contexts.push(this); }
    async resume() { this.state = 'running'; }
    async close() { this.state = 'closed'; }
    createGain() { return node(); }
    createMediaStreamSource() { return node(); }
    createBuffer(channels, length, rate) { return {duration: length / rate, copyToChannel() {}}; }
    createBufferSource() { const result = {...node(), start(time) { this.startTime = time; }, stop() { this.stopped = true; }}; this.sources.push(result); return result; }
  }
  class Worklet { constructor() { Object.assign(this, node()); this.port = {postMessage() {}}; worklets.push(this); } }
  class Socket {
    static OPEN = 1;
    constructor(url) { this.url = url; this.readyState = 1; this.bufferedAmount = 0; this.sent = []; sockets.push(this); }
    send(data) { this.sent.push(JSON.parse(data)); }
    close() { this.closed = true; this.readyState = 3; }
  }
  const context = {
    $: el, document: {createElement: () => new Element()},
    window: {AudioContext: Context, AudioWorkletNode: Worklet, WebSocket: Socket, addEventListener() {}},
    navigator: {mediaDevices: {getUserMedia: async () => { micRequests++; return options.media ? options.media(stream) : stream; }}},
    AudioContext: Context, AudioWorkletNode: Worklet, WebSocket: Socket, SaathiAudio: audio,
    location: {protocol: 'http:', host: '127.0.0.1:8000'},
    setInterval, clearInterval, setTimeout, clearTimeout,
    api: async () => ({configured: options.configured !== false}),
    render: (state) => rendered.push(state), announce: (text) => { el('status').textContent = text; }, load: async () => {},
  };
  vm.runInNewContext(source, context);
  await tick();
  return {el, tracks, sockets, contexts, worklets, rendered,
    get micRequests() { return micRequests; },
    click: (id) => el(id).listeners.click(),
    emit: (event) => sockets[0].onmessage({data: JSON.stringify(event)}),
    start: () => el('voice-start').listeners.click(),
    stop: async () => { el('voice-end').listeners.click(); await tick(); },
  };
}

test('missing Gemini key shows setup and does not request microphone', async () => {
  const h = await harness({configured: false});
  assert.equal(h.el('voice-start').disabled, true);
  assert.equal(h.el('voice-state').textContent, 'Setup needed');
  assert.match(h.el('voice-message').textContent, /GEMINI_API_KEY/);
  assert.equal(h.micRequests, 0);
});

test('ready connection sends PCM to localhost, mute stops input, end releases resources', async () => {
  const h = await harness();
  await h.start();
  try {
    assert.equal(h.sockets[0].url, 'ws://127.0.0.1:8000/api/voice/stream');
    h.emit({type: 'ready', max_seconds: 300});
    const speech = new Int16Array(320).fill(2000).buffer;
    h.worklets[0].port.onmessage({data: speech});
    h.worklets[0].port.onmessage({data: speech});
    assert.equal(h.sockets[0].sent[0].type, 'audio');
    h.click('voice-mute');
    assert.equal(h.tracks[0].enabled, false);
    assert.equal(h.sockets[0].sent.at(-1).type, 'mute');
    const count = h.sockets[0].sent.length;
    h.worklets[0].port.onmessage({data: new ArrayBuffer(3200)});
    assert.equal(h.sockets[0].sent.length, count);
    h.click('voice-mute');
    assert.equal(h.tracks[0].enabled, true);
  } finally { await h.stop(); }
  assert.equal(h.tracks[0].stopped, true);
  assert.equal(h.contexts[0].state, 'closed');
  assert.equal(h.sockets[0].closed, true);
  assert.equal(h.worklets[0].disconnected, true);
});

test('microphone rejection never opens a remote connection', async () => {
  const h = await harness({media: async () => { const error = new Error(); error.name = 'NotAllowedError'; throw error; }});
  await h.start();
  assert.match(h.el('voice-message').textContent, /Microphone access was denied/);
  assert.equal(h.sockets.length, 0);
  assert.equal(h.contexts[0].state, 'closed');
});

test('ending during permission request stops the late microphone stream', async () => {
  let release;
  const h = await harness({media: (stream) => new Promise((resolve) => { release = () => resolve(stream); })});
  const starting = h.start();
  await tick();
  await h.stop();
  release();
  await starting;
  assert.equal(h.tracks[0].stopped, true);
  assert.equal(h.sockets.length, 0);
});

test('quota error releases microphone and gives the provider explanation', async () => {
  const h = await harness();
  await h.start();
  h.emit({type: 'error', message: 'Gemini quota exhausted. Try after the limit resets.'});
  await tick();
  assert.match(h.el('voice-message').textContent, /quota exhausted/);
  assert.equal(h.tracks[0].stopped, true);
  assert.equal(h.sockets[0].closed, true);
});

test('Gemini interruption clears scheduled audio immediately', async () => {
  const h = await harness();
  await h.start();
  try {
    h.emit({type: 'ready', max_seconds: 300});
    h.emit({type: 'content', assistant_turn: 1, user_turn: 1, content: {outputTranscription: {text: 'Namaste'}, modelTurn: {parts: [{inlineData: {data: Buffer.alloc(480).toString('base64'), mimeType: 'audio/pcm;rate=24000'}}]}}});
    assert.equal(h.el('voice-state').textContent, 'Speaking');
    h.emit({type: 'content', assistant_turn: 1, user_turn: 2, content: {interrupted: true}});
    assert.equal(h.contexts[0].sources[0].stopped, true);
    assert.equal(h.el('voice-state').textContent, 'Listening');
  } finally { await h.stop(); }
});

test('pending and saved server events update the screen; discard sends no arbitrary tool', async () => {
  const h = await harness();
  await h.start();
  try {
    h.emit({type: 'ready', max_seconds: 300});
    h.emit({type: 'savings', state: {saved_paise: 0}, pending: {amount_rupees: '30.00'}});
    assert.equal(h.el('voice-pending').hidden, false);
    h.click('voice-discard');
    assert.deepEqual(h.sockets[0].sent.at(-1), {type: 'discard'});
    h.emit({type: 'savings', state: {saved_paise: 3000}, pending: null, output: {status: 'saved', recorded_rupees: '30.00'}});
    assert.equal(h.el('voice-pending').hidden, true);
    assert.equal(h.rendered.at(-1).saved_paise, 3000);
  } finally { await h.stop(); }
});

test('PCM conversion is little endian and preserves signed samples', () => {
  const bytes = new ArrayBuffer(6);
  const view = new DataView(bytes);
  view.setInt16(0, -32768, true); view.setInt16(2, 0, true); view.setInt16(4, 32767, true);
  const decoded = audio.decodePCM(audio.encodePCM(bytes));
  assert.equal(decoded[0], -1); assert.equal(decoded[1], 0); assert.equal(decoded[2], 32767 / 32768);
  assert.throws(() => audio.decodePCM('AA=='));
});

test('silence flush is immediate locally, interim captions replace, and late captions do not overwrite Speaking', async () => {
  const h = await harness();
  await h.start();
  try {
    h.emit({type: 'ready', max_seconds: 300});
    const speech = new Int16Array(320).fill(2000).buffer;
    h.worklets[0].port.onmessage({data: speech}); h.worklets[0].port.onmessage({data: speech});
    assert.equal(h.el('voice-state').textContent, 'Hearing you');
    for (let i = 0; i < 23; i++) h.worklets[0].port.onmessage({data: new ArrayBuffer(640)});
    assert.equal(h.sockets[0].sent.at(-1).type, 'finish');
    assert.equal(h.el('voice-state').textContent, 'Thinking');
    assert.equal(h.el('voice-timing').hidden, false);
    for (const text of ['Hello', 'Hello there']) {
      h.emit({type: 'content', user_turn: 0, caption_turn: 1, content: {interimInputTranscription: {text}}});
    }
    h.emit({type: 'content', user_turn: 1, caption_turn: 1, content: {inputTranscription: {text: 'Hello there'}}});
    const row = h.el('voice-transcript').children[0];
    assert.equal(row.children[1].textContent, 'Hello there');
    assert.equal(row.dataset.interim, 'false');
    h.emit({type: 'content', assistant_turn: 1, content: {modelTurn: {parts: [{inlineData: {data: Buffer.alloc(480).toString('base64'), mimeType: 'audio/pcm;rate=24000'}}]}}});
    assert.equal(h.el('voice-state').textContent, 'Speaking');
    h.emit({type: 'content', user_turn: 1, content: {inputTranscription: {text: '!'}}});
    assert.equal(h.el('voice-state').textContent, 'Speaking');
  } finally { await h.stop(); }
});

test('Finish speaking flushes an active utterance and the support card reports actual availability', async () => {
  const h = await harness();
  await h.start();
  try {
    h.emit({type: 'ready', max_seconds: 300});
    const speech = new Int16Array(320).fill(2000).buffer;
    h.worklets[0].port.onmessage({data: speech}); h.worklets[0].port.onmessage({data: speech});
    h.click('voice-finish');
    assert.equal(h.sockets[0].sent.at(-1).type, 'finish');
    assert.equal(h.el('voice-state').textContent, 'Thinking');
    h.emit({type: 'savings', state: {}, pending: null, output: {status: 'human_help_unavailable', connected: false, message: 'Human support is not connected in this demo.'}});
    assert.equal(h.el('voice-support').hidden, false);
    assert.match(h.el('voice-support-message').textContent, /not connected/);
  } finally { await h.stop(); }
});

for (const rate of [16000, 44100, 48000]) {
  test(`microphone worklet resamples ${rate} Hz into exact 16 kHz PCM packets`, () => {
    const packets = [];
    let Processor;
    const scope = {sampleRate: rate,
      AudioWorkletProcessor: class { constructor() { this.port = {postMessage: (data) => packets.push(data)}; } },
      registerProcessor: (name, type) => { Processor = type; },
    };
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/pcm-worklet.js'), 'utf8'), scope);
    const processor = new Processor();
    const count = rate / 10;
    for (let offset = 0; offset < count; offset += 128) {
      processor.process([[new Float32Array(Math.min(128, count - offset)).fill(0.5)]], [[new Float32Array(128)]]);
    }
    assert.equal(packets.length, 5);
    assert.ok(packets.every((packet) => packet.byteLength === 640));
    // Fractional-rate averaging can round a half-LSB either way.
    // Check every sample within one PCM quantization step, not just the ends.
    for (const packet of packets) {
      const pcm = new DataView(packet);
      for (let offset = 0; offset < pcm.byteLength; offset += 2) {
        assert.ok(Math.abs(pcm.getInt16(offset, true) - 16384) <= 1);
      }
    }
  });
}
