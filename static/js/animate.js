// Plays the figure animations each time a figure scrolls into view.
//
// Two kinds of figures take part:
// - plots: a <figure data-animated-svg="..."> shows a PNG; this script swaps in the SVG named in the attribute.
//   tools/export_animated_plots.py names each moving part "<figure>--<kind>--<step>--<number>".
// - the pipeline: a <figure data-animated> whose moving parts carry "--step" in their style.
//
// A figure's resting state is its finished picture. Only this script hides the moving parts (class "anim-ready"),
// so if it fails, or the visitor asked for reduced motion, every figure stays complete. The movements and their
// timings are in static/css/index.css; their order comes from each part's step.

const PLAY_WHEN_VISIBLE = 0.4; // share of a figure that must be on screen to start it
const PART_ID = /--([a-z]+)--(\d+)--\d+$/;

function markParts(svg) {
  for (const part of svg.querySelectorAll('[id*="--"]')) {
    const match = PART_ID.exec(part.id);
    if (match === null) continue;
    const [, kind, step] = match;
    part.classList.add('anim-part', `anim-${kind}`);
    part.style.setProperty('--step', step);
  }
}

async function swapInSvg(figure) {
  const url = figure.dataset.animatedSvg;
  const img = figure.querySelector('img');
  if (img === null) throw new Error(`${url}: the figure has no <img> to replace`);
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  const svg = new DOMParser().parseFromString(await response.text(), 'image/svg+xml').documentElement;
  if (svg.nodeName !== 'svg') throw new Error(`${url}: not an SVG file`);
  // The figure's width sets the size; the viewBox keeps the shape.
  svg.removeAttribute('width');
  svg.removeAttribute('height');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', img.alt);
  svg.classList.add('plot-svg');
  markParts(svg);
  img.replaceWith(document.importNode(svg, true));
}

function makeObserver() {
  return new IntersectionObserver(
    (entries) => {
      for (const { target, intersectionRatio, isIntersecting } of entries) {
        if (intersectionRatio >= PLAY_WHEN_VISIBLE) target.classList.add('is-playing');
        // Reset only once the figure has fully left the screen, so small scrolls do not restart it.
        else if (!isIntersecting) target.classList.remove('is-playing');
      }
    },
    { threshold: [0, PLAY_WHEN_VISIBLE] },
  );
}

function start() {
  // With reduced motion, the SVGs still replace the PNGs (they stay sharp when zoomed), but nothing moves.
  const observer = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? null : makeObserver();
  const watch = (figure) => {
    if (observer === null) return;
    figure.classList.add('anim-ready');
    observer.observe(figure);
  };
  for (const figure of document.querySelectorAll('figure[data-animated]')) watch(figure);
  for (const figure of document.querySelectorAll('figure[data-animated-svg]')) {
    swapInSvg(figure)
      .then(() => watch(figure))
      .catch((error) => console.error('Animated figure kept as PNG:', error));
  }
}

start();
