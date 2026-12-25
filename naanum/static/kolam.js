// A kolam is drawn at the doorstep each morning to welcome people. One unbroken line goes around every dot.

/**
 * One line that passes on both sides of every dot. `dots` must be odd: the line goes round twice and then meets itself.
 * Returns the line as [x, y] points and the place of each dot, all measured from the middle.
 */
export function kolam({ dots, radius, swing, steps = 24 }) {
  const at = (angle, distance) => [distance * Math.sin(angle), -distance * Math.cos(angle)];
  const count = dots * steps;
  const line = Array.from({ length: count + 1 }, (_, i) => {
    const angle = (i / count) * 4 * Math.PI;
    return at(angle, radius + swing * Math.cos((dots / 2) * angle));
  });
  return { line, dots: Array.from({ length: dots }, (_, i) => at((i / dots) * 2 * Math.PI, radius)) };
}

export const pathOf = (line) => `M${line.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join('L')}Z`;
