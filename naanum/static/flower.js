// Every voice is a flower. It is a bud at first, and opens petal by petal while someone listens.

export const COLOURS = 6; // in style.css

/** The same voice has the same flower everywhere: its colour, and how many petals, how long. */
export function flowerOf(id) {
  const count = 7 + (id * 5) % 6;
  return {
    colour: id % COLOURS,
    petals: Array.from({ length: count }, (_, i) => ({ turn: Math.round(360 / count * i), long: 0.78 + 0.42 * Math.abs(Math.sin(i * 2.1 + id * 1.7)) })),
  };
}

/** How many petals are open. The last one waits for the end of the voice. */
export const opened = (count, heard) => (heard > 0 ? Math.min(count, Math.max(1, Math.floor(heard * count))) : 0);

/** Draws the flower of a voice into an empty svg. */
export function plant(svg, id) {
  const { colour, petals } = flowerOf(id);
  svg.dataset.colour = colour;
  svg.replaceChildren(...petals.map(({ turn, long }) => {
    const petal = document.createElementNS('http://www.w3.org/2000/svg', 'ellipse');
    petal.setAttribute('rx', (56 / petals.length + 1.5).toFixed(1));
    petal.setAttribute('ry', 13);
    petal.style.setProperty('--turn', `${turn}deg`);
    petal.style.setProperty('--long', long.toFixed(2));
    return petal;
  }));
}

/** A flower to look at, for rows that open a voice elsewhere. A voice that is out is in full bloom. */
export function flower(id, out = false) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'flower');
  svg.setAttribute('viewBox', '-38 -38 76 76');
  svg.setAttribute('aria-hidden', 'true');
  plant(svg, id);
  bloom(svg, out ? 1 : 0);
  return svg;
}

export function bloom(svg, heard) {
  const open = opened(svg.childElementCount, heard);
  [...svg.children].forEach((petal, i) => petal.classList.toggle('open', i < open));
}
