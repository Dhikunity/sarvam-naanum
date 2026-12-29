// What someone sees of their own voice once it is posted.

const bare = (text) => text.toLowerCase().replace(/[\p{P}\s]+/gu, ' ').trim();

/** The languages its words can be read in: their own first, then those where the words really differ. */
export function tongues(captions, own) {
  const theirs = bare(captions[own].text);
  return [own, ...Object.keys(captions).filter((language) => language !== own && bare(captions[language].text) !== theirs)];
}

/** What came back, as [kind, count]. Only for a voice that is out, and nothing that is still zero. */
export function reactions({ status, reach, naanum, reposted, responded }) {
  if (status !== 'published') return [];
  return Object.entries({ heard: reach, naanum, reposted, responded }).filter(([, count]) => count > 0);
}
