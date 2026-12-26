// One set of bars, four arrangements. Every height comes from the real
// recording (see web/tools/build_signal.py). Scroll position drives the morph.
import { $, $$, calm, clamp, fitCanvas, lerp } from './util.js';
import { SIGNS } from './signs.js';
import { mountTapper } from './tapper.js';

const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const STEEL = hex('#8FA0AD'), YELLOW = hex('#FFC52E'), DIM = hex('#33414E'), RED = hex('#F0694A'), GREEN = hex('#35BC86');
const ease = (t) => (t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);

export function initSignal(data) {
  const section = $('#signal'), steps = $$('#steps li');
  const n = data.raw.length, per = n / 6;
  const tapper = mountTapper($('#signal-tapper'), 'idle', { hammer: false });
  let progress = calm ? 1 : 0;
  let shown = -1;

  // Where bar i sits in arrangement k: x, y (top), width, height, colour.
  function layout(k, i, w, h) {
    const slot = w / n, base = h * .82, tall = h * .66;
    if (k === 0) { const v = Math.max(3, data.raw[i] * h * .8); return [i * slot, h / 2 - v / 2, slot * .62, v, STEEL]; }
    if (k === 1) {
      const f = (i / n) * data.nyquist, kept = f >= 300 && f <= 8000;
      const v = Math.max(3, data.spectrum[i] * tall * (kept ? 1 : .45));
      return [i * slot, base - v, slot * .62, v, kept ? YELLOW : DIM];
    }
    const g = Math.floor(i / per), j = i % per, sign = data.signs[g];
    if (k === 2) {
      const gw = w / 6, bw = gw * .62;
      const v = clamp(sign.value / sign.high / 2.4, .06, 1) * tall;
      return [g * gw + gw * .19 + (j / per) * bw, base - v, bw / per + .6, v, sign.outside ? RED : GREEN];
    }
    const u = (i + .5) / n, on = u <= data.probability;
    const v = h * .2;
    return [i * slot, h * .56 - v / 2, slot * .62, v, on ? (u < .5 ? YELLOW : RED) : DIM];
  }

  $('#signal-verdict').textContent = `Three classifiers weigh every measurement and vote. Here the defect score is ${Math.round(data.probability * 100)}%.`;
  const view = fitCanvas($('#signal-canvas'), draw);
  function draw(v = view) {
    if (!v?.w) return;
    const { ctx: c, w, h } = v;
    c.clearRect(0, 0, w, h);
    const s = progress * 3, k = Math.min(2, Math.floor(s)), raw = clamp((s - k - .3) / .5);
    for (let i = 0; i < n; i++) {
      const t = ease(clamp(raw * 1.35 - (i / n) * .35));
      const a = layout(k, i, w, h), b = layout(k + 1, i, w, h);
      c.fillStyle = `rgb(${a[4].map((q, z) => Math.round(lerp(q, b[4][z], t)))})`;
      c.beginPath();
      const bw = Math.max(1, lerp(a[2], b[2], t));
      c.roundRect(lerp(a[0], b[0], t), lerp(a[1], b[1], t), bw, lerp(a[3], b[3], t), Math.min(3, bw / 2));
      c.fill();
    }
    labels(c, w, h, s);
  }

  function labels(c, w, h, s) {
    const small = w < 520, base = h * .82;
    c.font = `600 ${small ? 13 : 16}px Archivo, sans-serif`;
    c.textBaseline = 'alphabetic';
    const at = (k) => clamp(1 - Math.abs(s - k) * 4);
    const text = (str, x, y, color, align = 'center') => { c.fillStyle = color; c.textAlign = align; c.fillText(str, x, y); };
    if ((c.globalAlpha = at(0))) {
      text('0 s', 0, h * .97, '#A9B7C2', 'left');
      text(`${data.duration.toFixed(1)} s`, w, h * .97, '#A9B7C2', 'right');
    }
    if ((c.globalAlpha = at(1))) {
      for (const f of [300, 8000]) {
        const x = f / data.nyquist * w;
        c.fillStyle = '#fff'; c.fillRect(x - 1, h * .1, 2, base - h * .1 + 10);
        text(`${f.toLocaleString('en')} Hz`, f === 300 ? x + 8 : x, base + 32, '#fff', f === 300 ? 'left' : 'center');
      }
    }
    if ((c.globalAlpha = at(2))) {
      const y = base - h * .66 / 2.4;
      c.setLineDash([7, 7]); c.strokeStyle = '#fff'; c.lineWidth = 2;
      c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); c.setLineDash([]);
      text('Top of the usual range', 0, y - 10, '#fff', 'left');
      data.signs.forEach((sign, g) => {
        const words = small ? [SIGNS[g].short] : SIGNS[g].name.split(' ');
        c.font = `600 ${small ? 13 : 15}px Archivo, sans-serif`;
        words.forEach((word, q) => text(word, (g + .5) * w / 6, base + 26 + q * (small ? 14 : 19), '#E3EAEE'));
      });
    }
    if ((c.globalAlpha = at(3))) {
      const x = data.probability * w, big = small ? 60 : 104;
      c.font = `780 ${big}px Archivo, sans-serif`;
      text(`${Math.round(data.probability * 100)}%`, 0, h * .36, '#fff', 'left');
      c.font = `600 ${small ? 13 : 16}px Archivo, sans-serif`;
      c.fillStyle = '#fff'; c.fillRect(w / 2 - 1, h * .42, 2, h * .28);
      text('50%: reported as a defect from here', Math.min(w / 2, w - (small ? 120 : 140)), h * .77, '#fff');
      c.fillRect(x - 1.5, h * .435, 3, h * .25);
    }
    c.globalAlpha = 1;
  }

  function set(p) {
    progress = p;
    const s = p * 3, active = clamp(Math.floor(s + .42), 0, 3);
    steps.forEach((li, i) => li.style.setProperty('--p', clamp(s + .42 - i).toFixed(3)));
    if (active !== shown) {
      shown = active;
      steps.forEach((li, i) => li.classList.toggle('on', i === active));
      tapper.mood = ['listen', 'idle', 'puzzled', data.probability >= .5 ? 'alarm' : 'happy'][active];
    }
    draw();
  }
  ScrollTrigger.create({ trigger: section, start: 'top top', end: 'bottom bottom', scrub: calm ? true : .5, animation: gsap.fromTo({ p: 0 }, { p: 0 }, { p: 1, ease: 'none', onUpdate() { set(this.targets()[0].p); } }) });
  document.fonts?.ready.then(() => draw());
  set(0);
}
