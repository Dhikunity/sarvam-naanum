// One talk with the helper, a Sarvam Voice Agent. The page is connected straight to Sarvam, with an address that works once.

const RATE = 16000, CONNECT_SECONDS = 12;

const packed = (bytes) => btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(''));
const unpacked = (text) => Uint8Array.from(atob(text), (letter) => letter.charCodeAt(0));

/** Words can arrive in parts: longer each time, or one after another. */
export function addTo(log, who, text) {
  const last = log.at(-1);
  if (last?.who !== who) log.push({ who, text });
  else last.text = text.startsWith(last.text) ? text : `${last.text} ${text}`;
}

/**
 * `sound` is Sarvam's BrowserAudioInterface. `address()` asks our server for {url, seconds}. `check(text)` gives 'ok' or 'help'.
 * `on.end` gets 'over', 'help', or why it couldn't go on. It is called once.
 */
export function createTalk({ sound, address, check, on, Socket = globalThis.WebSocket, hearSeconds = 5 }) {
  let socket = null, ready = false, over = false, limit = null;
  let checked = Promise.resolve(), playing = Promise.resolve(), turn = 0;

  const send = (message) => { if (socket?.readyState === 1) socket.send(JSON.stringify({ origin: 'client', timestamp: Date.now() / 1000, ...message })); };

  function end(why = 'over') {
    if (over) return;
    over = true;
    clearTimeout(limit);
    socket?.close();
    sound.stop().catch(() => {});
    on.end(why);
  }

  function look(text) { // the helper's answer waits for this
    const looking = check(text).then((found) => { if (found !== 'ok') end('help'); }, (problem) => end(problem?.code ?? 'unavailable'));
    checked = Promise.all([checked, looking]);
  }

  function play(bytes) {
    const mine = turn;
    playing = playing.then(() => checked).then(() => { if (!over && mine === turn) return sound.output(bytes, RATE); }).catch(() => {});
  }

  function arrived(message) {
    if (over) return;
    if (message.type === 'server.action.interaction_connected') { ready = true; clearTimeout(limit); limit = setTimeout(end, socket.seconds * 1000); on.ready(socket.seconds); }
    else if (message.type === 'server.system.ping') send({ type: 'client.system.pong', event_id: message.event_id });
    else if (message.type === 'server.action.interaction_end') end();
    else if (message.type === 'server.event.user_interrupt') { turn += 1; sound.interrupt(); }
    else if (message.type === 'server.media.audio_chunk' && message.audio_base64) play(unpacked(message.audio_base64));
    else if (message.type === 'server.event.transcription' && message.content?.trim()) {
      const text = message.content.trim();
      if (message.role !== 'bot') look(text);
      on.said(message.role === 'bot' ? 'bot' : 'user', text);
    }
  }

  return {
    end: () => end(),
    async begin() {
      // First the microphone. If it is blocked, or another app holds it and it gives no sound, no talk has been used up.
      try {
        let heard, waited;
        const hearing = new Promise((done, fail) => { heard = done; waited = fail; });
        hearing.catch(() => {});
        await sound.start((bytes) => { heard(); send({ type: 'client.media.audio_chunk', audio_base64: packed(bytes), format: 'audio/wav', sample_rate: RATE }); });
        const patience = setTimeout(waited, hearSeconds * 1000);
        await hearing.finally(() => clearTimeout(patience));
      } catch { if (!over) return end('helper_mic'); }
      if (over) return sound.stop().catch(() => {}); // they left while the microphone was still starting, so it came on after end() turned it off
      let line;
      try { line = await address(); } catch (problem) { return end(problem?.code ?? 'unavailable'); }
      if (over) return;
      socket = new Socket(line.url);
      socket.seconds = line.seconds;
      limit = setTimeout(() => end('unavailable'), CONNECT_SECONDS * 1000);
      socket.onopen = () => send({ type: 'client.action.interaction_start' });
      socket.onmessage = ({ data }) => { try { arrived(JSON.parse(data)); } catch { end('unavailable'); } };
      socket.onclose = () => end(ready ? 'over' : 'unavailable');
    },
  };
}
