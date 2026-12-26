export const $ = (s, el = document) => el.querySelector(s);
export const $$ = (s, el = document) => [...el.querySelectorAll(s)];
export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Small seeded random, so drawings look the same on every visit. */
export function seeded(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Keeps a canvas sharp at any size and redraws when it resizes. */
export function fitCanvas(canvas, draw) {
  const ctx = canvas.getContext('2d');
  const view = { ctx, w: 0, h: 0 };
  const fit = () => {
    const { width, height } = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const dpr = Math.min(devicePixelRatio || 1, 2);
    view.w = width; view.h = height;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    draw(view);
  };
  new ResizeObserver(fit).observe(canvas);
  fit();
  return view;
}

/** Tracks whether an element is on screen, so off-screen canvases stay idle. */
export function onScreen(el, change) {
  new IntersectionObserver(([e]) => change(e.isIntersecting)).observe(el);
}

export function bytes(b64) {
  return Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
}

/** Arrow-key movement for a tablist. */
export function tabKeys(list, pick) {
  list.addEventListener('keydown', (e) => {
    const tabs = $$('[role=tab]', list);
    const at = tabs.indexOf(document.activeElement);
    const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
    let to = step ? (at + step + tabs.length) % tabs.length : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : -1;
    if (at < 0 || to < 0) return;
    e.preventDefault();
    tabs[to].focus();
    pick(tabs[to]);
  });
}
