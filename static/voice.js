(() => {
  'use strict';
  let current = null;
  let configured = false;
  let rows = new Map();

  function status(label, message, mode = 'idle') {
    $('voice-state').textContent = label;
    $('voice-state').dataset.state = mode;
    if (message !== undefined) $('voice-message').textContent = message;
  }
  function caption(id, speaker, text, append = true) {
    $('transcript-empty').hidden = true;
    let row = rows.get(id);
    if (!row) {
      const article = document.createElement('div');
      article.className = `transcript-row ${speaker === 'You' ? 'user' : 'assistant'}`;
      const label = document.createElement('strong');
      label.textContent = speaker;
      const content = document.createElement('p');
      article.append(label, content);
      $('voice-transcript').append(article);
      row = {article, content};
      rows.set(id, row);
      if (rows.size > 100) { const oldest = rows.keys().next().value; rows.get(oldest).article.remove(); rows.delete(oldest); }
    }
    row.content.textContent = append ? row.content.textContent + text : text;
    $('voice-transcript').scrollTop = $('voice-transcript').scrollHeight;
  }
  function showPending(pending) {
    $('voice-pending').hidden = !pending;
    if (pending) $('voice-pending-amount').textContent = `₹${pending.amount_rupees} awaiting confirmation`;
  }
  function updateTiming(session) {
    const timing = session.timing;
    if (!timing?.speechEnded) return;
    const elapsed = (at) => at === null ? 'waiting' : at <= timing.speechEnded ? 'while speaking' : `${((at - timing.speechEnded) / 1000).toFixed(1)}s`;
    $('voice-timing').textContent = `Captions: ${elapsed(timing.captionAt)} · Reply: ${elapsed(timing.replyAt)} after speech`;
    $('voice-timing').hidden = false;
  }
  function userCaption(id, text, interim) {
    const committed = rows.get(id)?.committed || '';
    caption(id, 'You', committed + text, false);
    rows.get(id).article.dataset.interim = String(interim);
    if (!interim) rows.get(id).committed = committed + text;
  }
  function send(session, message) {
    if (current === session && session.socket?.readyState === WebSocket.OPEN) session.socket.send(JSON.stringify(message));
  }
  function idle(session) {
    if (current !== session) return;
    if (session.waiting && !session.muted) {
      status('Thinking', 'Saathi is preparing a short reply…', 'thinking');
      return;
    }
    status(session.muted ? 'Microphone muted' : 'Listening', session.muted ? 'Unmute when you are ready to speak.' : 'Your turn. Ask a question or record savings.', session.muted ? 'idle' : 'listening');
  }
  async function stop(message = 'Conversation ended. Confirmed savings are saved.', error = false) {
    const session = current;
    if (session) send(session, {type: 'end'});
    current = null;
    if (session) {
      clearInterval(session.timer);
      clearTimeout(session.timeout);
      session.socket?.close();
      session.stream?.getTracks().forEach((track) => track.stop());
      if (session.worklet) { session.worklet.port.onmessage = null; session.worklet.disconnect(); }
      session.source?.disconnect();
      session.silent?.disconnect();
      session.playback?.clear();
      if (session.context && session.context.state !== 'closed') await session.context.close().catch(() => {});
    }
    // A newer session may have started while AudioContext.close() was pending.
    if (current) return;
    $('voice-start').disabled = !configured;
    $('voice-start').hidden = false;
    $('voice-end').hidden = true;
    $('voice-mute').hidden = true;
    $('voice-finish').disabled = true;
    $('voice-play').hidden = true;
    $('voice-check').disabled = false;
    $('voice-timer').hidden = true;
    showPending(null);
    status(error ? 'Connection issue' : 'Ended', message, error ? 'error' : 'idle');
    if (session?.ready) await load();
  }
  async function checkSetup() {
    if (current) return;
    $('voice-check').disabled = true;
    try {
      const result = await api('/api/voice/status');
      configured = result.configured;
      const capable = Boolean(navigator.mediaDevices?.getUserMedia && window.AudioContext && window.AudioWorkletNode && window.WebSocket);
      $('voice-start').disabled = !configured || !capable;
      $('voice-setup').open = !configured;
      if (!capable) status('Browser unavailable', 'Open this app in Chrome or Edge on localhost to use live audio.', 'error');
      else if (configured) status('Ready to connect', 'Gemini key found. Click Talk to Saathi to test model access and free quota. Headphones help prevent echo.', 'ready');
      else status('Setup needed', 'Add GEMINI_API_KEY in the local .env file, then click Check setup. No OpenAI key is needed.', 'setup');
    } catch {
      configured = false;
      $('voice-start').disabled = true;
      status('Server unavailable', 'Restart the local server with start.ps1, then click Check setup.', 'error');
    } finally { $('voice-check').disabled = false; }
  }
  function receive(session, event) {
    if (current !== session) return;
    if (event.type === 'error') { void stop(event.message, true); return; }
    if (event.type === 'ready') {
      session.ready = true;
      clearTimeout(session.timeout);
      session.startedAt = Date.now();
      $('voice-timer').textContent = '00:00 / 05:00';
      $('voice-timer').hidden = false;
      $('voice-mute').hidden = false;
      $('voice-finish').disabled = false;
      $('voice-mute').textContent = 'Mute microphone';
      $('voice-mute').setAttribute('aria-pressed', 'false');
      session.timer = setInterval(() => {
        const elapsed = Math.floor((Date.now() - session.startedAt) / 1000);
        $('voice-timer').textContent = `${String(Math.floor(elapsed / 60)).padStart(2, '0')}:${String(elapsed % 60).padStart(2, '0')} / 05:00`;
        if (elapsed >= event.max_seconds) void stop('Five-minute limit reached. Your entries are saved; start again when ready.');
      }, 1000);
      idle(session);
      return;
    }
    if (event.type === 'savings') {
      render(event.state);
      showPending(event.pending);
      $('voice-discard').disabled = false;
      if (event.output?.status === 'saved') announce(`Voice entry saved: ₹${event.output.recorded_rupees}.`);
      if (event.output?.status === 'cancelled') $('voice-message').textContent = 'Pending entry discarded. Nothing was saved.';
      if (event.output?.status?.startsWith('human_help_')) {
        $('voice-support').hidden = false;
        $('voice-support-message').textContent = event.output.message;
      }
      return;
    }
    if (event.type !== 'content') return;
    const content = event.content;
    if (content.interrupted) {
      session.waiting = false;
      session.playback.clear();
      if (session.lastAssistant && rows.has(session.lastAssistant)) caption(session.lastAssistant, 'Saathi · AI', ' [Interrupted — some text may not have been spoken.]');
      idle(session);
    }
    if (content.interimInputTranscription?.text || content.inputTranscription?.text) {
      const id = `user-${event.caption_turn ?? event.user_turn}`;
      if (content.interimInputTranscription?.text) userCaption(id, content.interimInputTranscription.text, true);
      if (content.inputTranscription?.text) userCaption(id, content.inputTranscription.text, false);
      if (session.timing && session.timing.captionAt === null) session.timing.captionAt = Date.now();
      updateTiming(session);
    }
    if (content.outputTranscription?.text) {
      session.lastAssistant = `assistant-${event.assistant_turn}`;
      caption(session.lastAssistant, 'Saathi · AI', content.outputTranscription.text);
    }
    if (!content.interrupted) {
      for (const part of content.modelTurn?.parts || []) {
        if (part.inlineData?.data) {
          session.waiting = false;
          if (session.timing && session.timing.replyAt === null) {
            // Scheduled playback begins after this small jitter allowance.
            const queuedMs = Math.max(30, (session.playback.nextTime - session.context.currentTime) * 1000);
            session.timing.replyAt = Date.now() + queuedMs;
          }
          session.playback.play(part.inlineData.data, part.inlineData.mimeType || 'audio/pcm;rate=24000');
          updateTiming(session);
        }
      }
    }
    if (content.turnComplete) {
      session.waiting = false;
      if (!session.playback.sources.size) idle(session);
    }
  }
  async function start() {
    if (current || !configured) return;
    const session = {socket: null, stream: null, context: null, muted: false, ready: false};
    current = session;
    $('voice-start').hidden = true;
    $('voice-end').hidden = false;
    $('voice-check').disabled = true;
    status('Microphone permission', 'Allow microphone access in your browser to begin.', 'thinking');
    rows = new Map();
    $('voice-transcript').querySelectorAll('.transcript-row').forEach((row) => row.remove());
    $('transcript-empty').hidden = false;
    $('voice-support').hidden = true;
    $('voice-timing').hidden = true;
    try {
      // Create and resume during the user's click to unlock sound playback.
      session.context = new AudioContext({latencyHint: 'interactive'});
      session.context.onstatechange = () => {
        if (current === session) $('voice-play').hidden = session.context.state !== 'suspended';
      };
      await session.context.resume();
      if (current !== session) return;
      session.stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1}});
      if (current !== session) { session.stream.getTracks().forEach((track) => track.stop()); return; }
      await session.context.audioWorklet.addModule('/static/pcm-worklet.js');
      if (current !== session) return;
      session.playback = new SaathiAudio.Playback(session.context, (playing) => {
        if (current !== session) return;
        if (playing) status('Speaking', 'You can interrupt Saathi at any time.', 'speaking');
        else idle(session);
      });
      session.source = session.context.createMediaStreamSource(session.stream);
      session.worklet = new AudioWorkletNode(session.context, 'pcm-capture');
      session.silent = session.context.createGain();
      session.silent.gain.value = 0;
      session.source.connect(session.worklet);
      session.worklet.connect(session.silent);
      session.silent.connect(session.context.destination);
      session.gate = new SaathiAudio.CaptureGate({
        onAudio: (data) => {
          if (session.socket.bufferedAmount > 64000) { void stop('The audio upload fell behind. Check your network and try again.', true); return; }
          send(session, {type: 'audio', data: SaathiAudio.encodePCM(data)});
        },
        onStart: () => {
          session.waiting = false;
          session.timing = {speechEnded: null, captionAt: null, replyAt: null};
          $('voice-timing').hidden = true;
          status('Hearing you', 'Speak naturally. Pause briefly when you finish, or tap Finish speaking.', 'listening');
        },
        onEnd: (lastSpeechAt) => {
          if (current !== session) return;
          session.timing.speechEnded = lastSpeechAt;
          session.waiting = true;
          send(session, {type: 'finish'});
          updateTiming(session);
          if (!session.playback.sources.size) idle(session);
        },
      });
      session.worklet.port.onmessage = ({data}) => {
        if (current !== session || !session.ready || session.muted) return;
        session.gate.feed(data);
      };
      status('Connecting', 'Connecting to Gemini Live…', 'thinking');
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
      session.socket = new WebSocket(`${protocol}//${location.host}/api/voice/stream`);
      session.timeout = setTimeout(() => { if (current === session) void stop('Gemini setup timed out. Check the key, network and model access, then retry.', true); }, 40000);
      session.socket.onmessage = ({data}) => {
        if (current !== session) return;
        try { receive(session, JSON.parse(data)); }
        catch { void stop('An unexpected Gemini audio event stopped the session. Please restart.', true); }
      };
      session.socket.onclose = () => { if (current === session) void stop(session.ready ? 'Gemini ended the connection. Your confirmed entries remain saved.' : 'Could not open the voice connection. Restart the local server and check setup.', !session.ready); };
      session.socket.onerror = () => { if (current === session) void stop('The voice connection failed. Check that the local server is running and try again.', true); };
    } catch (error) {
      if (current !== session) return;
      const messages = {NotAllowedError: 'Microphone access was denied. Allow the microphone for this page, then try again.', NotFoundError: 'No microphone was found. Connect one and try again.', NotReadableError: 'The microphone is busy or unavailable. Close other apps using it and try again.'};
      await stop(messages[error.name] || 'Could not initialize browser audio. Try Chrome or Edge, allow sound and microphone access, then retry.', true);
    }
  }
  $('voice-start').addEventListener('click', start);
  $('voice-end').addEventListener('click', () => void stop());
  $('voice-check').addEventListener('click', checkSetup);
  $('voice-mute').addEventListener('click', () => {
    const session = current;
    if (!session?.ready) return;
    session.muted = !session.muted;
    $('voice-finish').disabled = session.muted;
    session.stream.getAudioTracks().forEach((track) => { track.enabled = !session.muted; });
    session.worklet.port.postMessage('reset');
    session.gate.reset();
    if (session.muted) send(session, {type: 'mute'});
    $('voice-mute').textContent = session.muted ? 'Unmute microphone' : 'Mute microphone';
    $('voice-mute').setAttribute('aria-pressed', String(session.muted));
    idle(session);
  });
  $('voice-finish').addEventListener('click', () => {
    const session = current;
    if (!session?.ready || session.muted) return;
    if (!session.gate.finish()) send(session, {type: 'finish'});
  });
  $('voice-play').addEventListener('click', async () => {
    const session = current;
    if (!session) return;
    try {
      await session.context.resume();
      if (current === session) $('voice-play').hidden = session.context.state === 'running';
    } catch {
      if (current === session) status('Audio paused', 'Click Enable Saathi’s audio to try again.', 'error');
    }
  });
  $('voice-discard').addEventListener('click', () => {
    if (!current?.ready) return;
    $('voice-discard').disabled = true;
    send(current, {type: 'discard'});
  });
  window.addEventListener('pagehide', () => void stop());
  void checkSetup();
})();
