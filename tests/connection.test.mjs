import assert from 'node:assert/strict';
import test from 'node:test';
import { connect } from '../naanum/static/connection.js';

function setup(t) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'] });
  const sockets = [], seen = { messages: [], away: 0 };
  class FakeSocket {
    constructor(url) { this.url = url; this.sent = []; this.closed = false; sockets.push(this); }
    send(text) { this.sent.push(JSON.parse(text)); }
    close() { this.closed = true; }
    arrive(message) { this.onmessage({ data: JSON.stringify(message) }); }
  }
  const connection = connect({ as: 'seat', seat: 's' }, {
    WebSocket: FakeSocket, location: { protocol: 'https:', host: 'naanum.test' },
    onMessage: (message) => seen.messages.push(message), onAway: () => { seen.away += 1; },
  });
  return { sockets, seen, connection, wait: (ms) => t.mock.timers.tick(ms) };
}

test('it says who it is, answers pings, and passes on everything else', (t) => {
  const { sockets: [socket], seen } = setup(t);
  assert.equal(socket.url, 'wss://naanum.test/api/live/socket');
  socket.onopen();
  socket.arrive({ type: 'ping' });
  socket.arrive({ type: 'state' });
  assert.deepEqual(socket.sent, [{ as: 'seat', seat: 's' }, { type: 'here' }]);
  assert.deepEqual(seen.messages, [{ type: 'state' }]);
});

test('it connects again by itself', (t) => {
  const { sockets, seen, wait } = setup(t);
  sockets[0].onopen(); sockets[0].onclose();
  assert.equal(seen.away, 1);
  wait(1000);
  assert.equal(sockets.length, 2);
  sockets[1].onopen();
  assert.deepEqual(sockets[1].sent, [{ as: 'seat', seat: 's' }]);
});

test('a connection that has gone quiet is replaced', (t) => {
  const { sockets, seen, wait } = setup(t);
  sockets[0].onopen(); sockets[0].arrive({ type: 'ping' });
  for (let second = 0; second < 14; second++) wait(1000);
  assert.ok(sockets[0].closed && seen.away >= 1 && sockets.length >= 2);
});

test('it connects again when the server dropped a sleeping phone, but not after a last word', (t) => {
  const { sockets, wait } = setup(t);
  sockets[0].onopen(); sockets[0].arrive({ type: 'dropped' }); sockets[0].onclose();
  wait(1000);
  assert.equal(sockets.length, 2);
  for (const type of ['moved']) { sockets[1].onopen(); sockets[1].arrive({ type }); sockets[1].onclose(); }
  wait(60000);
  assert.equal(sockets.length, 2);
});

test('nothing is sent or reopened after it is closed', (t) => {
  const { sockets, connection, seen, wait } = setup(t);
  sockets[0].onopen();
  connection.close();
  connection.send({ type: 'hold' });
  wait(60000);
  assert.ok(sockets[0].closed);
  assert.equal(sockets.length, 1);
  assert.equal(sockets[0].sent.length, 1);
  assert.equal(seen.away, 0);
});
