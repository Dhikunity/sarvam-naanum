// Keeps one page in touch with the live talk server, and joins again when the network drops.
//
// Everything is an ordinary request, because some hosts allow nothing else. The server holds each question for a few
// seconds, so news arrives the moment it happens. Asking again needs no timer, so it goes on while a tab is hidden.

const QUIET_MS = 12000; // the server answers at least every 5 seconds
const LAST = ['refused', 'moved', 'declined', 'seat', 'unavailable']; // after these the server is finished with us

const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

export function connect(hello, { onMessage, onAway, fetch = globalThis.fetch.bind(globalThis) }) {
  let line = null, over = false, asking = null, sending = Promise.resolve();

  async function call(path, { body, on, stop = new AbortController(), ...options } = {}) {
    const tooLong = setTimeout(() => stop.abort(), QUIET_MS);
    try {
      const reply = await fetch(`/api/live${path}`, {
        ...options, signal: stop.signal, ...(body && { method: 'POST', body: JSON.stringify(body) }), headers: on ? { 'X-Naanum-Line': on } : {},
      });
      if (!reply.ok) throw Object.assign(new Error('refused'), { forgotten: reply.status < 500 });
      return reply.status === 204 ? null : await reply.json();
    } finally { clearTimeout(tooLong); }
  }

  /** One lost request is nothing to worry anyone about. */
  async function twice(request) {
    try { return await request(); } catch (error) {
      if (over || error.forgotten) throw error;
      await pause(500);
      return request();
    }
  }

  function hear(messages) {
    for (const { message } of messages) {
      if (over) return;
      if (message.type === 'dropped') throw new Error('we were asleep');
      if (LAST.includes(message.type)) over = true;
      onMessage(message);
    }
  }

  async function stay() {
    while (!over) {
      try {
        const joined = await call('/join', { body: hello });
        if (over) return void (joined.line && goodbye(joined.line)); // closed while we were joining
        line = joined.line;
        let last = joined.messages.at(-1)?.n ?? 0;
        hear(joined.messages);
        while (!over) {
          const { messages } = await twice(() => {
            asking = new AbortController();
            return call(`/next?after=${last}`, { on: line, stop: asking });
          });
          last = messages.at(-1)?.n ?? last;
          hear(messages);
        }
      } catch {
        line = null;
        if (over) return;
        onAway();
        await pause(1000);
      }
    }
  }

  const goodbye = (on) => call('/say', { body: { type: 'bye' }, on, keepalive: true }).catch(() => {});

  // Closing the tab tells the other person at once. The browser may bring this page back later, and then it joins again.
  globalThis.addEventListener?.('pagehide', () => { if (!over && line) goodbye(line); });
  stay();
  return {
    /** In order, one after another. Nothing is sent while we are away. */
    send(message) {
      const on = line;
      if (over || !on) return;
      sending = sending.then(() => !over && line === on && twice(() => call('/say', { body: message, on }))).catch(() => {});
    },
    close() {
      if (over) return;
      over = true;
      asking?.abort();
      if (line) goodbye(line);
      line = null;
    },
  };
}
