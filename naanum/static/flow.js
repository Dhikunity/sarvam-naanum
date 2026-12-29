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

/** What Naanum really did with these two sentences on 29 December 2026: the Kind Filter beeped the insult, and Mayura translated the rest. */
export const EXAMPLES = [
  { from: 'hi-IN', said: 'कल मैंने पहली बार स्टेज पर डांस किया! एक बेवकूफ़ आदमी हँस रहा था, लेकिन मेरे सारे दोस्त मेरे साथ नाचने लगे!', rough: 'बेवकूफ़',
    read: { 'en-IN': 'Yesterday was my first time dancing on stage! One was laughing, but all my friends started dancing!',
      'ta-IN': 'நேத்துதான் first time நான் stage-ல dance ஆடினேன்! ஒருத்தர் சிரிச்சிட்டு இருந்தாரு, ஆனா என் friends எல்லாரும் dance பண்ண ஆரம்பிச்சுட்டாங்க!' } },
  { from: 'ta-IN', said: 'நேத்து எங்க காலேஜ் பேண்ட் முதல் தடவையா மேடை ஏறுச்சு. ஒரு முட்டாள் கத்திட்டே இருந்தான். ஆனா எல்லாரும் எங்க கூட சேர்ந்து பாடினாங்க!', rough: 'முட்டாள்',
    read: { 'hi-IN': 'कल, हमारे college band ने first time stage पर perform किया। वो चिल्ला रहा था। लेकिन फिर भी, वे हमारे साथ sing कर रहे थे!' } },
];
export function exampleFor(language) {
  const example = EXAMPLES.find(({ read }) => read[language]) ?? EXAMPLES[0], to = example.read[language] ? language : 'en-IN';
  return { ...example, to, read: example.read[to] };
}
