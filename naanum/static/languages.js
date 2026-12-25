// Every language Sarvam can write down and translate, in its own script. The same list is in config.py.

const listed = (code, own, english, voice = false) => ({ code, own, english, voice });

/** `voice` means Sarvam can also speak it. */
const ALL = [
  listed('en-IN', 'English', 'English', true),
  listed('ta-IN', 'தமிழ்', 'Tamil', true),
  listed('hi-IN', 'हिन्दी', 'Hindi', true),
  listed('as-IN', 'অসমীয়া', 'Assamese'),
  listed('bn-IN', 'বাংলা', 'Bengali', true),
  listed('brx-IN', 'बड़ो', 'Bodo'),
  listed('doi-IN', 'डोगरी', 'Dogri'),
  listed('gu-IN', 'ગુજરાતી', 'Gujarati', true),
  listed('kn-IN', 'ಕನ್ನಡ', 'Kannada', true),
  listed('ks-IN', 'کٲشُر', 'Kashmiri'),
  listed('kok-IN', 'कोंकणी', 'Konkani'),
  listed('mai-IN', 'मैथिली', 'Maithili'),
  listed('ml-IN', 'മലയാളം', 'Malayalam', true),
  listed('mni-IN', 'ꯃꯩꯇꯩꯂꯣꯟ', 'Manipuri'),
  listed('mr-IN', 'मराठी', 'Marathi', true),
  listed('ne-IN', 'नेपाली', 'Nepali'),
  listed('od-IN', 'ଓଡ଼ିଆ', 'Odia', true),
  listed('pa-IN', 'ਪੰਜਾਬੀ', 'Punjabi', true),
  listed('sa-IN', 'संस्कृतम्', 'Sanskrit'),
  listed('sat-IN', 'ᱥᱟᱱᱛᱟᱲᱤ', 'Santali'),
  listed('sd-IN', 'सिन्धी', 'Sindhi'),
  listed('te-IN', 'తెలుగు', 'Telugu', true),
  listed('ur-IN', 'اردو', 'Urdu'),
];
const find = (code) => ALL.find((one) => one.code === code);

export const LANGUAGES = ALL.map(({ code }) => code);
export const hasVoice = (code) => find(code).voice;
export const englishName = (code) => find(code).english;

/** For lang="…". Sarvam writes Odia as od-IN, and browsers know it as or. */
export const htmlLang = (code) => (code === 'od-IN' ? 'or' : code.split('-')[0]);

/** What someone reading `reader` calls this language. */
export function nameOf(code, reader) {
  const { english } = find(code);
  if (reader === 'en-IN') return english;
  try {
    const name = new Intl.DisplayNames([htmlLang(reader)], { type: 'language' }).of(htmlLang(code));
    return name === htmlLang(code) ? english : name;
  } catch { return english; }
}

/** Fills a list to choose from. Each language is in its own script, with its English name for anyone helping. */
export function fillLanguages(select) {
  select.replaceChildren(...ALL.map(({ code, own, english }) => {
    const option = document.createElement('option');
    option.value = code;
    option.textContent = own === english ? own : `${own} (${english})`;
    return option;
  }));
}

// Which languages are written in each script. The first is the usual guess. The same list is in turns.py.
const SCRIPTS = [
  [0x0B80, 0x0BFF, ['ta-IN']],
  [0x0900, 0x097F, ['hi-IN', 'mr-IN', 'ne-IN', 'kok-IN', 'mai-IN', 'doi-IN', 'brx-IN', 'sa-IN', 'sd-IN', 'ks-IN', 'sat-IN']],
  [0x0980, 0x09FF, ['bn-IN', 'as-IN', 'mni-IN', 'sat-IN']],
  [0x0A00, 0x0A7F, ['pa-IN']],
  [0x0A80, 0x0AFF, ['gu-IN']],
  [0x0B00, 0x0B7F, ['od-IN', 'sat-IN']],
  [0x0C00, 0x0C7F, ['te-IN']],
  [0x0C80, 0x0CFF, ['kn-IN']],
  [0x0D00, 0x0D7F, ['ml-IN']],
  [0x0600, 0x077F, ['ur-IN', 'ks-IN', 'sd-IN']],
  [0x1C50, 0x1C7F, ['sat-IN']],
  [0xABC0, 0xABFF, ['mni-IN']],
];

/** People often type a language that isn't the one on screen, so the script decides when it can. */
export function languageOf(text, chosen) {
  const seen = SCRIPTS.map(() => 0);
  for (const letter of text.replace(/[।॥]/g, '')) { // many scripts share this full stop
    const code = letter.codePointAt(0), at = SCRIPTS.findIndex(([first, last]) => first <= code && code <= last);
    if (at >= 0) seen[at] += 1;
  }
  const most = Math.max(...seen);
  if (!most) return chosen;
  const languages = SCRIPTS[seen.indexOf(most)][2];
  return languages.includes(chosen) ? chosen : languages[0];
}
