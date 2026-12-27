// A small drawing for each topic, for the circles above the feed.

const DRAWN = {
  hackathon: '<path d="M8.5 7L3.5 12l5 5M15.5 7l5 5-5 5M13.4 5l-2.8 14"/>',
  open: '<path d="M4 5.5h16v11h-8.5L7 20.5v-4H4z"/><path d="M8.5 11h.1M12 11h.1M15.5 11h.1"/>',
  unstuck: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M18 6l-2.5 2.5M8.5 15.5L6 18"/>',
  first_job: '<rect x="3.5" y="8" width="17" height="11.5" rx="2"/><path d="M9 8V5.5h6V8M3.5 13h17"/>',
  new_place: '<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
  kindness: '<path d="M12 20S4 15 4 9.3A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 8 2.3C20 15 12 20 12 20z"/>',
  money: '<path d="M7 5h10M7 9.5h10M7 5h3.5a4.5 4.5 0 0 1 0 9H7l7.5 6"/>',
  studies: '<path d="M12 7c-2-1.7-5-2-8-1.7v12.4c3-.3 6 0 8 1.7 2-1.7 5-2 8-1.7V5.3C17 5 14 5.3 12 7zM12 7v12.4"/>',
  change: '<path d="M5 10a7.5 7.5 0 0 1 13.5-2M19 4v4.5h-4.5M19 14a7.5 7.5 0 0 1-13.5 2M5 20v-4.5h4.5"/>',
  proud: '<path d="M12 3.8l2.5 5.2 5.7.7-4.2 3.9 1.1 5.6L12 16.4l-5.1 2.8L8 13.6 3.8 9.7l5.7-.7z"/>',
};

export function drawTopic(name) {
  const sign = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  sign.setAttribute('viewBox', '0 0 24 24');
  sign.setAttribute('aria-hidden', 'true');
  sign.innerHTML = DRAWN[name] ?? DRAWN.open;
  return sign;
}
