// The voice that goes with the signs. It is quiet until someone asks for it, because a computer voice costs money and a room may be quiet.

/** `use({ load })` names the voice of what is signed now. `load` gives an address or a blob, or null when there is nothing to hear. */
export function createHearing({ audio, onBlocked, onProblem }) {
  let source = null, on = false, ready = false, made = null;

  async function load() {
    const mine = source;
    if (!mine || ready) return ready;
    try {
      const sound = await mine.load();
      if (source !== mine || !on) return false;
      if (!sound) { on = false; return false; }
      audio.src = typeof sound === 'string' ? sound : made = URL.createObjectURL(sound);
      return ready = true;
    } catch (problem) {
      if (source === mine) { on = false; onProblem(problem?.code ? problem : { code: 'unavailable' }); }
      return false;
    }
  }

  return {
    get possible() { return source !== null; },
    get on() { return on; },
    get speaking() { return on && ready && !audio.paused && !audio.ended; },
    /** They paused in the middle of it. */
    get unfinished() { return on && ready && !audio.ended && audio.currentTime > 0; },
    async use(next) {
      audio.pause();
      if (made) URL.revokeObjectURL(made);
      source = next; ready = false; made = null;
      if (on) await load();
    },
    turnOn() { on = true; return load(); },
    turnOff() { on = false; audio.pause(); },
    play(fromTheStart) {
      if (!on || !ready || (audio.ended && !fromTheStart)) return;
      if (fromTheStart) audio.currentTime = 0;
      audio.play().catch((problem) => { if (problem.name === 'NotAllowedError') onBlocked(); }); // a phone may want one more touch
    },
    pause() { audio.pause(); },
  };
}
