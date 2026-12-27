import assert from 'node:assert/strict';
import test, { afterEach } from 'node:test';
import { addTo, createTalk } from '../naanum/static/talk.js';

const talks = []; // every one is hung up afterwards, or its timers would keep the tests waiting
afterEach(() => talks.splice(0).forEach((talk) => talk.end()));

const soon = () => new Promise((done) => setTimeout(done, 5));

function setUp({ check = async () => 'ok', address = async () => ({ url: 'wss://a.sarvam.ai/x', seconds: 120 }), start = async () => {}, silent = false } = {}) {
  const heard = [], sockets = [], happened = [];
  const sound = {
    async start(give) { this.give = give; await start(); if (!silent) give(new Uint8Array([7])); }, async stop() { heard.push('stopped'); },
    async output(bytes) { heard.push([...bytes]); }, interrupt() { heard.push('interrupted'); },
  };
  class Socket {
    constructor(url) { this.url = url; this.sent = []; this.readyState = 0; sockets.push(this); }
    send(text) { this.sent.push(JSON.parse(text)); }
    close() { this.readyState = 3; this.onclose?.(); }
    open() { this.readyState = 1; this.onopen(); }
    say(message) { this.onmessage({ data: JSON.stringify(message) }); }
  }
  const talk = createTalk({ sound, check, address, Socket, hearSeconds: 0.02, on: { ready: () => happened.push('ready'), said: (who, text) => happened.push(`${who}: ${text}`), end: (why) => happened.push(`end ${why}`) } });
  talks.push(talk);
  return { talk, sound, heard, sockets, happened };
}
const voice = (...bytes) => ({ type: 'server.media.audio_chunk', status: 'pending', audio_base64: Buffer.from(bytes).toString('base64') });
const words = (role, content) => ({ type: 'server.event.transcription', role, content });

test('a talk begins, and carries both voices', async () => {
  const { talk, sound, sockets, heard, happened } = setUp();
  await talk.begin();
  const [socket] = sockets;
  sound.give(new Uint8Array([9])); // before the line is open nothing is sent
  socket.open();
  assert.equal(socket.sent[0].type, 'client.action.interaction_start');
  socket.say({ type: 'server.action.interaction_connected' });
  sound.give(new Uint8Array([1, 2]));
  assert.deepEqual(socket.sent.slice(1).map(({ type, audio_base64, sample_rate }) => [type, audio_base64, sample_rate]), [['client.media.audio_chunk', 'AQI=', 16000]]);
  socket.say(words('bot', 'Hello')); socket.say(voice(1, 0)); socket.say(voice(2, 0));
  await soon();
  assert.deepEqual(heard, [[1, 0], [2, 0]]);
  assert.deepEqual(happened, ['ready', 'bot: Hello']);
});

test('it stays alive by answering pings', async () => {
  const { talk, sockets } = setUp();
  await talk.begin(); sockets[0].open();
  sockets[0].say({ type: 'server.system.ping', event_id: 'e1' });
  assert.deepEqual([sockets[0].sent[1].type, sockets[0].sent[1].event_id], ['client.system.pong', 'e1']);
});

test('nothing is answered aloud before what was said has been checked', async () => {
  let pass;
  const { talk, sockets, heard } = setUp({ check: () => new Promise((done) => { pass = done; }) });
  await talk.begin(); sockets[0].open();
  sockets[0].say(words('user', 'My first day')); sockets[0].say(voice(1, 0));
  await soon();
  assert.deepEqual(heard, []);
  pass('ok'); await soon();
  assert.deepEqual(heard, [[1, 0]]);
});

test('danger ends the talk at once, and nothing more is heard', async () => {
  const { talk, sockets, heard, happened } = setUp({ check: async () => 'help' });
  await talk.begin(); sockets[0].open();
  sockets[0].say(words('user', 'x')); sockets[0].say(voice(1, 0));
  await soon();
  assert.deepEqual(heard, ['stopped']);
  assert.equal(happened.at(-1), 'end help');
  assert.equal(sockets[0].readyState, 3);
});

test('if the check fails, the talk ends as well', async () => {
  const { talk, sockets, happened } = setUp({ check: async () => { throw { code: 'daily_limit' }; } });
  await talk.begin(); sockets[0].open(); sockets[0].say(words('user', 'x')); await soon();
  assert.equal(happened.at(-1), 'end daily_limit');
});

test('speaking over it makes it stop', async () => {
  let pass;
  const { talk, sockets, heard } = setUp({ check: () => new Promise((done) => { pass = done; }) });
  await talk.begin(); sockets[0].open();
  sockets[0].say(words('user', 'a')); sockets[0].say(voice(1, 0)); sockets[0].say({ type: 'server.event.user_interrupt' }); sockets[0].say(voice(2, 0));
  pass('ok'); await soon();
  assert.deepEqual(heard, ['interrupted', [2, 0]]);
});

test('without a microphone no talk is used up', async () => {
  let asked = 0;
  const { talk, happened } = setUp({ start: async () => { throw new Error('no'); }, address: async () => { asked += 1; } });
  await talk.begin();
  assert.equal(asked, 0);
  assert.equal(happened.at(-1), 'end helper_mic');
});

test('a microphone that gives no sound uses up no talk either', async () => {
  let asked = 0;
  const { talk, happened, heard } = setUp({ silent: true, address: async () => { asked += 1; } });
  await talk.begin();
  assert.equal(asked, 0);
  assert.deepEqual([happened, heard], [['end helper_mic'], ['stopped']]);
});

test('a limit, a line that never opens and a normal goodbye each end once', async () => {
  const limit = setUp({ address: async () => { throw { code: 'daily_limit' }; } });
  await limit.talk.begin(); await soon();
  assert.deepEqual(limit.happened, ['end daily_limit']);
  const closed = setUp();
  await closed.talk.begin(); closed.sockets[0].close(); await soon();
  assert.deepEqual(closed.happened, ['end unavailable']);
  const usual = setUp();
  await usual.talk.begin(); usual.sockets[0].open(); usual.sockets[0].say({ type: 'server.action.interaction_connected' });
  usual.sockets[0].say({ type: 'server.action.interaction_end' }); usual.talk.end(); await soon();
  assert.deepEqual(usual.happened, ['ready', 'end over']);
});

test('leaving while it is still connecting opens no line', async () => {
  let give;
  const { talk, sockets, happened } = setUp({ address: () => new Promise((done) => { give = done; }) });
  const beginning = talk.begin(); await soon();
  talk.end(); give({ url: 'wss://a.sarvam.ai/x', seconds: 120 }); await beginning;
  assert.equal(sockets.length, 0);
  assert.deepEqual(happened, ['end over']);
});

test('leaving while the microphone is still starting turns it off again, whether it starts or fails', async () => {
  for (const settle of ['done', 'fail']) {
    let waiting, asked = 0;
    const { talk, sockets, heard, happened } = setUp({ start: () => new Promise((done, fail) => { waiting = { done, fail }; }), address: async () => { asked += 1; } });
    const beginning = talk.begin(); await soon();
    talk.end();
    assert.deepEqual(heard, ['stopped']); // too early: the microphone isn't on yet
    waiting[settle](); await beginning;
    assert.deepEqual(heard, ['stopped', 'stopped'], settle);
    assert.deepEqual([happened, asked, sockets.length], [['end over'], 0, 0]);
  }
});

test('words that arrive in parts become one bubble', () => {
  const log = [];
  addTo(log, 'user', 'My first'); addTo(log, 'user', 'My first day'); addTo(log, 'user', 'was good.'); addTo(log, 'bot', 'Nice');
  assert.deepEqual(log, [{ who: 'user', text: 'My first day was good.' }, { who: 'bot', text: 'Nice' }]);
});
