// The way of one voice, step by step: from the button, through each thing the server really does, to the phone again.
// Nothing here is guessed. The server says which step it is at, and beside.js draws it.

const LAST = ['ready', 'stopped'];

export function createFlow() {
  let steps = [], from = 0; // where the steps of the request on its way begin
  const add = (name, state, more = {}) => steps.push({ name, state, by: [], ...more });
  const close = (state) => steps.forEach((step) => { if (step.state === 'doing' || step.state === 'waiting') step.state = state; });
  return {
    get steps() { return steps; },
    clear() { steps = []; from = 0; },
    speaking() { steps = []; add('speak', 'doing'); },
    /** It has been said, but nothing leaves the phone yet. */
    holding() { close('done'); add('held', 'waiting'); },
    sending() {
      if (!steps.length || steps.some(({ name, state }) => LAST.includes(name) || state === 'stopped')) { steps = []; add('type', 'done'); }
      close('done');
      add('send', 'doing');
      from = steps.length;
    },
    /** What the server says it has done so far, for this request. */
    reached(told) {
      if (!told.length) return;
      steps[from - 1].state = 'done';
      told.forEach(({ name, by, done, ms }, i) => { steps[from + i] = { ...steps[from + i], name, by, ms, state: done ? 'done' : 'doing' }; });
    },
    answered({ next, said }) {
      if (next === 'stopped') return this.stopped();
      close('done');
      if (said) this.words(said);
      add(next, next === 'ready' ? 'done' : 'waiting');
    },
    stopped() { close('stopped'); if (!steps.some(({ state }) => state === 'stopped')) add('stopped', 'stopped'); },
    /** Their own words, and what others will read. */
    words(said, read) {
      if (said) steps[0].words = said;
      const translating = steps.findLast(({ name }) => name === 'translating');
      if (read && translating) translating.words = read;
    },
  };
}

/** Whether this request carries something a person said. */
export const followed = (path, options) => options?.method === 'POST'
  && /^\/(hear|share|stories\/\d+\/ask|teller\/(clips\/\d+|questions\/\d+\/answer|waiting\/\d+\/choice))$/.test(path);

/** How a request ended, or null when nothing at all should be shown: someone may be in danger. */
export function endOf(path, body) {
  if (body?.result === 'help' || body?.danger) return null;
  if (path === '/hear') return { next: 'yes', said: body.text };
  return { next: { choose: 'choose', refused: 'stopped' }[body?.result] ?? 'ready' };
}

/** What Naanum really did with these two sentences on 26 December 2026: the Kind Filter beeped the insult, and Mayura translated the rest. */
export const EXAMPLES = [
  { from: 'hi-IN', said: 'तीन रात से सोया नहीं। उस बेवकूफ़ सीनियर ने हँसकर कहा, तुझसे नहीं होगा। आज सुबह मेरा ऐप हिंदी में बोला!', rough: 'बेवकूफ़',
    read: { 'en-IN': 'I\'ve been up all night. The senior said with a laugh, it won\'t be possible for you. My app spoke in Hindi this morning!',
      'ta-IN': 'நான் whole night-உம் தூங்கவே இல்ல. Senior சிரிச்சிட்டே, உங்களால முடியாதுன்னு சொன்னாரு. இன்னைக்கு காலைல என் app Hindi-ல பேசுச்சு!' } },
  { from: 'ta-IN', said: 'மூணு நாளா தூங்கல. அந்த முட்டாள் சீனியர், உன்னால முடியாதுன்னு சிரிச்சான். இன்னைக்கு காலைல என் ஆப் பேச ஆரம்பிச்சுது!', rough: 'முட்டாள்',
    read: { 'hi-IN': 'मैं तीन दिन तक जागती रही। Senior हँसे और बोले कि आप नहीं कर सकते। मेरा app आज सुबह ही मुझसे बात करना शुरू कर दिया है!' } },
];
export function exampleFor(language) {
  const example = EXAMPLES.find(({ read }) => read[language]) ?? EXAMPLES[0], to = example.read[language] ? language : 'en-IN';
  return { ...example, to, read: example.read[to] };
}
