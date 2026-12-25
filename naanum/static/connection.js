// Keeps one page connected to the live talk server, and connects again when the network drops.

const QUIET_MS = 12000; // the server sends something at least every 5 seconds
const LAST = ['refused', 'moved', 'declined', 'seat', 'unavailable']; // after these the server is finished with us

export function connect(hello, { onMessage, onAway, WebSocket = globalThis.WebSocket, location = globalThis.location }) {
  let socket = null, heard = 0, over = false;

  function open() {
    const mine = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/live/socket`);
    socket = mine; heard = Date.now();
    mine.onopen = () => mine.send(JSON.stringify(hello));
    mine.onmessage = ({ data }) => {
      if (mine !== socket) return;
      heard = Date.now();
      const message = JSON.parse(data);
      if (message.type === 'ping') return mine.send('{"type":"here"}');
      if (LAST.includes(message.type)) stop();
      if (message.type !== 'dropped') onMessage(message); // we were asleep. onclose brings us back.
    };
    mine.onclose = () => { if (mine === socket) lost(); };
  }

  function lost() {
    socket = null;
    onAway();
    if (!over) setTimeout(() => { if (!over && !socket) open(); }, 1000);
  }

  function stop() { over = true; clearInterval(watching); }

  const watching = setInterval(() => {
    if (!socket || Date.now() - heard < QUIET_MS) return;
    const stale = socket;
    lost(); // closing a dead connection can take a minute, so don't wait for it
    stale.close();
  }, 1000);

  open();
  return {
    send(message) { if (!over && socket?.readyState !== 0) socket?.send(JSON.stringify(message)); },
    close() { const mine = socket; stop(); socket = null; mine?.close(); },
  };
}
