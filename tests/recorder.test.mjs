import assert from 'node:assert/strict';
import test from 'node:test';
import { createRecorder, LONGEST_SECONDS } from '../naanum/static/recorder.js';

const settle = async () => { for (let i = 0; i < 5; i++) await Promise.resolve(); };

function setup(t, { answer, supported = ['audio/webm;codecs=opus'] } = {}) {
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval', 'Date'] });
  const seen = { done: [], errors: [], states: [], stopped: 0, cancelled: 0, asked: 0, type: null, streams: [] };
  const stream = { getTracks: () => [{ stop: () => { seen.stopped += 1; } }] };
  class FakeMediaRecorder extends EventTarget {
    static isTypeSupported(type) { return supported.includes(type); }
    constructor(_, options) { super(); this.state = 'inactive'; this.mimeType = options.mimeType ?? ''; seen.type = options.mimeType; }
    start() { this.state = 'recording'; }
    stop() {
      this.state = 'inactive';
      this.dispatchEvent(Object.assign(new Event('dataavailable'), { data: new Blob(['sound']) }));
      this.dispatchEvent(new Event('stop'));
    }
  }
  const devices = { getUserMedia: () => { seen.asked += 1; return answer ? answer(stream) : Promise.resolve(stream); } };
  const button = new EventTarget();
  const recorder = createRecorder({
    button, maxSeconds: LONGEST_SECONDS, devices, MediaRecorder: FakeMediaRecorder,
    onDone: (blob) => seen.done.push(blob), onError: (code) => seen.errors.push(code), onState: (state) => seen.states.push(state),
    onCancel: () => { seen.cancelled += 1; }, onStream: (sound) => seen.streams.push(sound),
  });
  const send = (type, extra = {}) => button.dispatchEvent(Object.assign(new Event(type, { cancelable: true }), { button: 0, ...extra }));
  return { seen, recorder, stream, send, wait: (ms) => t.mock.timers.tick(ms) };
}

test('holding records and letting go finishes', async (t) => {
  const { seen, send, wait } = setup(t);
  send('pointerdown'); await settle(); wait(2000); send('pointerup');
  assert.equal(seen.done.length, 1);
  assert.equal(seen.stopped, 1, 'the microphone is switched off');
  assert.equal(seen.states.at(-1).phase, 'idle');
});

test('a quick tap keeps recording until the next tap', async (t) => {
  const { seen, send, wait } = setup(t);
  send('pointerdown'); await settle(); wait(100); send('pointerup'); send('click', { detail: 1 }); wait(3000);
  assert.equal(seen.done.length, 0);
  assert.equal(seen.states.at(-1).mode, 'tap');
  send('pointerdown'); send('pointerup'); send('click', { detail: 1 });
  assert.equal(seen.done.length, 1);
  assert.equal(seen.asked, 1, 'the second tap must not start again');
});

test('it stops by itself at 25 seconds and counts down', async (t) => {
  const { seen, send, wait } = setup(t);
  send('pointerdown'); await settle();
  assert.equal(seen.states.at(-1).left, 25);
  wait(15000);
  assert.equal(seen.states.at(-1).left, 10);
  wait(10000);
  assert.equal(seen.done.length, 1);
  send('pointerup');
  assert.equal(seen.done.length, 1);
});

for (const key of [' ', 'Enter']) {
  test(`the ${key === ' ' ? 'Space' : key} key works like holding, even when it repeats`, async (t) => {
    const { seen, send, wait } = setup(t);
    send('keydown', { key }); await settle(); wait(500); send('keydown', { key, repeat: true }); wait(1000); send('keyup', { key });
    assert.equal(seen.done.length, 1);
    assert.equal(seen.asked, 1);
  });
}

test('a click from a screen reader starts and stops', async (t) => {
  const { seen, send, wait } = setup(t);
  send('click', { detail: 0 }); await settle(); wait(2000);
  assert.equal(seen.states.at(-1).phase, 'recording');
  send('click', { detail: 0 });
  assert.equal(seen.done.length, 1);
});

test('letting go to answer the permission question never records by surprise', async (t) => {
  let allow;
  const { seen, send, wait, stream } = setup(t, { answer: () => new Promise((done) => { allow = done; }) });
  send('pointerdown'); wait(2000); send('pointercancel');
  allow(stream); await settle(); wait(3000);
  assert.deepEqual([seen.done.length, seen.stopped, seen.errors], [0, 1, ['mic_ready']]);
  assert.equal(seen.states.at(-1).phase, 'idle');
});

test('a blocked or missing microphone is explained', async (t) => {
  for (const [name, code] of [['NotAllowedError', 'mic_blocked'], ['NotFoundError', 'mic_missing']]) {
    await t.test(name, async (t) => {
      const { seen, send } = setup(t, { answer: () => Promise.reject(Object.assign(new Error(), { name })) });
      send('pointerdown'); await settle();
      assert.deepEqual(seen.errors, [code]);
      assert.equal(seen.states.at(-1).phase, 'idle');
    });
  }
});

test('leaving the screen throws the recording away', async (t) => {
  const { seen, send, wait, recorder } = setup(t);
  send('pointerdown'); await settle(); wait(1000); recorder.cancel();
  assert.deepEqual([seen.done.length, seen.stopped], [0, 1]);
});

test('iPhones, which cannot record WebM, use MP4', async (t) => {
  const { seen, send } = setup(t, { supported: ['audio/mp4'] });
  send('pointerdown'); await settle();
  assert.equal(seen.type, 'audio/mp4');
});

test('a recording that comes to nothing is reported, and a finished one is not', async (t) => {
  const { seen, recorder, send, wait } = setup(t);
  send('pointerdown'); await settle(); wait(2000); send('pointerup');
  recorder.cancel();
  assert.equal(seen.cancelled, 0, 'nothing was under way');
  send('pointerdown'); await settle(); wait(2000); recorder.cancel();
  assert.equal(seen.cancelled, 1);
});

test('a refused microphone is reported as nothing recorded', async (t) => {
  const { seen, send } = setup(t, { answer: () => Promise.reject(Object.assign(new Error(), { name: 'NotAllowedError' })) });
  send('pointerdown'); await settle();
  assert.equal(seen.cancelled, 1);
  assert.deepEqual(seen.errors, ['mic_blocked']);
});

test('the sound is offered for drawing only while it is being recorded', async (t) => {
  const { seen, send, stream, recorder, wait } = setup(t);
  send('pointerdown');
  assert.deepEqual(seen.streams, []);
  await settle(); wait(2000); send('pointerup');
  assert.deepEqual(seen.streams, [stream, null]);
  recorder.cancel();
  assert.deepEqual(seen.streams, [stream, null], 'it is not ended twice');
});

test('a tap anywhere on the recording screen can finish it too, and does nothing at other times', async (t) => {
  const { seen, recorder, send, wait } = setup(t);
  recorder.stop();
  assert.equal(seen.done.length, 0);
  send('pointerdown'); await settle(); wait(100); send('pointerup'); wait(3000);
  recorder.stop();
  assert.equal(seen.done.length, 1);
  assert.equal(seen.stopped, 1);
});

test('every text about the speaking time says the same number as the recorder', async () => {
  const { readFile, readdir } = await import('node:fs/promises');
  const home = new URL('../naanum/static/', import.meta.url);
  const files = ['i18n.js', ...(await readdir(new URL('screens/', home))).map((name) => `screens/${name}`)];
  let said = 0;
  for (const file of files) {
    const text = await readFile(new URL(file, home), 'utf8');
    assert.doesNotMatch(text, /(?<!\d)28 \p{L}/u, file);
    said += text.match(new RegExp(`(?<!\\d)${LONGEST_SECONDS} \\p{L}`, 'gu'))?.length ?? 0;
  }
  assert.ok(said >= 9 + 14, `only ${said} texts say it`); // three texts in three languages, and those of the other eight
  for (const file of ['page.js', 'speakout.js']) assert.match(await readFile(new URL(file, home), 'utf8'), /maxSeconds: LONGEST_SECONDS/);
});
