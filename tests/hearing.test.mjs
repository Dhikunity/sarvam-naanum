import assert from 'node:assert/strict';
import test from 'node:test';
import { createHearing } from '../naanum/static/hearing.js';

function setUp({ blocked = false } = {}) {
  const heard = [], problems = [];
  const audio = {
    paused: true, ended: false, currentTime: 0, src: '',
    play() { heard.push(this.currentTime); if (blocked) return Promise.reject(Object.assign(new Error(), { name: 'NotAllowedError' })); this.paused = false; this.ended = false; return Promise.resolve(); },
    pause() { this.paused = true; },
  };
  let stopped = 0;
  const hearing = createHearing({ audio, onBlocked: () => { stopped += 1; }, onProblem: (problem) => problems.push(problem) });
  return { hearing, audio, heard, problems, stopped: () => stopped };
}
const recording = (path) => ({ load: async () => path });

test('it is quiet until someone asks to hear the voice', async () => {
  const { hearing, heard } = setUp();
  let asked = 0;
  await hearing.use({ load: async () => { asked += 1; return '/voice'; } });
  hearing.play(true);
  assert.equal(hearing.on, false);
  assert.deepEqual([heard.length, asked], [0, 0]); // a computer voice costs money
});

test('once asked for, the voice starts with the signs, and pauses and goes on with them', async () => {
  const { hearing, audio, heard } = setUp();
  await hearing.use(recording('/voice'));
  assert.equal(await hearing.turnOn(), true);
  assert.equal(audio.src, '/voice');
  hearing.play(true);
  audio.currentTime = 3;
  hearing.pause();
  assert.equal(audio.paused, true);
  hearing.play(false);
  hearing.play(true);
  assert.deepEqual(heard, [0, 3, 0]);
});

test('a voice that has finished is not said again while the signs go on', async () => {
  const { hearing, audio, heard } = setUp();
  await hearing.use(recording('/voice'));
  await hearing.turnOn();
  hearing.play(true);
  assert.equal(hearing.speaking, true);
  Object.assign(audio, { ended: true, paused: true, currentTime: 9 });
  assert.equal(hearing.speaking, false);
  hearing.play(false);
  assert.equal(heard.length, 1);
});

test('turning it off is quiet at once, and it stays on for the next voice otherwise', async () => {
  const { hearing, audio } = setUp();
  await hearing.use(recording('/one'));
  await hearing.turnOn();
  hearing.play(true);
  await hearing.use(recording('/two'));
  assert.deepEqual([hearing.on, audio.paused, audio.src], [true, true, '/two']);
  hearing.play(true);
  hearing.turnOff();
  assert.deepEqual([hearing.on, audio.paused], [false, true]);
});

test('a voice that arrives after another one was opened is never played', async () => {
  const { hearing, audio } = setUp();
  let arrive;
  await hearing.use({ load: () => new Promise((done) => { arrive = done; }) });
  const first = hearing.turnOn();
  await Promise.all([hearing.use(recording('/two')), arrive('/one')]);
  assert.equal(await first, false);
  assert.equal(audio.src, '/two');
});

test('when it can’t be made it says why, and the signs go on without it', async () => {
  const { hearing, heard, problems } = setUp();
  await hearing.use({ load: async () => { throw { code: 'daily_limit' }; } });
  assert.equal(await hearing.turnOn(), false);
  hearing.play(true);
  assert.deepEqual([hearing.on, heard.length, problems], [false, 0, [{ code: 'daily_limit' }]]);
});

test('without a voice there is nothing to turn on', async () => {
  const { hearing } = setUp();
  await hearing.use(null);
  assert.equal(hearing.possible, false);
  await hearing.use(recording('/voice'));
  assert.equal(hearing.possible, true);
});

test('a phone that wants one more touch stops the signs too, so that both start together', async () => {
  const { hearing, stopped } = setUp({ blocked: true });
  await hearing.use(recording('/voice'));
  await hearing.turnOn();
  hearing.play(true);
  await new Promise((done) => setTimeout(done));
  assert.deepEqual([stopped(), hearing.on], [1, true]);
});
