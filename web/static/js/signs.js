// The six limits, as something you can drag. Limits and weights match
// SmartCrackDetector; tests/test_web.py checks this file against it.
import { $, calm, clamp, fitCanvas, lerp, onScreen, seeded, tabKeys } from './util.js';

const hz = (v) => `${Math.round(v).toLocaleString('en')} Hz`;
const fix = (n) => (v) => v.toFixed(n);

export const SIGNS = [
  { key: 'zero_crossing_rate_mean', name: 'Roughness', short: 'Rough', limit: .15, min: 0, max: .3, show: fix(3), text: 'How often the sound wave crosses zero. A rough surface makes a jittery wave with many crossings.', draw: rough },
  { key: 'spectral_centroid_mean', name: 'Brightness', short: 'Bright', limit: 2500, min: 500, max: 5000, show: hz, text: 'The balance point between low and high tones. Damaged steel tends to sound harsher and higher.', draw: bright },
  { key: 'high_freq_energy', name: 'High-pitched energy', short: 'High', limit: .01, min: .001, max: .2, log: true, show: fix(3), text: 'Energy in the top 30% of the spectrum. Small impacts at a crack throw energy up there.', draw: high },
  { key: 'onset_strength_std', name: 'Uneven rhythm', short: 'Uneven', limit: .5, min: 0, max: 2, show: fix(2), text: 'How much the beat of the train varies in strength. Even track gives an even beat.', draw: rhythm },
  { key: 'num_peaks', name: 'Sharp impacts', short: 'Impacts', limit: 10, min: 0, max: 40, whole: true, show: (v) => `${Math.round(v)} impacts`, text: 'A count of sudden, separate knocks in the recording.', draw: impacts },
  { key: 'rms_energy_std', name: 'Changing loudness', short: 'Loud', limit: .05, min: 0, max: .1, show: fix(3), text: 'How far the loudness swings from one moment to the next.', draw: loud },
];

const toPos = (s, v) => clamp(s.log ? Math.log(v / s.min) / Math.log(s.max / s.min) : (v - s.min) / (s.max - s.min));
const toVal = (s, p) => {
  const v = s.log ? s.min * (s.max / s.min) ** p : lerp(s.min, s.max, p);
  return s.whole ? Math.round(v) : v;
};

const INK = '#12181F', RED = '#D6432A', PALE = '#CFDAE0';
const line = (c, pts, color, width = 4) => {
  c.beginPath(); pts.forEach((p) => c.lineTo(...p));
  c.strokeStyle = color; c.lineWidth = width; c.lineJoin = c.lineCap = 'round'; c.stroke();
};
const rnd = (() => { const r = seeded(9); return Array.from({ length: 200 }, r); })();

function rough({ ctx: c, w, h }, p, t) {
  const mid = h / 2, pts = [];
  line(c, [[0, mid], [w, mid]], PALE, 2);
  const f = 3 + p * 26 * Math.min(1, w / 700);
  for (let x = 0; x <= w; x += 2) {
    const u = x / w;
    pts.push([x, mid + Math.sin(u * f * 6.283 + t * 1.6) * h * .3 * (.75 + .25 * Math.sin(u * 17 + f))]);
  }
  line(c, pts, INK);
  c.fillStyle = p > .5 ? RED : '#22A673';
  for (let i = 1; i < pts.length; i++) if ((pts[i][1] - mid) * (pts[i - 1][1] - mid) < 0) { c.beginPath(); c.arc(pts[i][0], mid, 5, 0, 7); c.fill(); }
}
function bright({ ctx: c, w, h }, p, t) {
  const n = 48, bw = w / n;
  for (let i = 0; i < n; i++) {
    const u = i / n;
    const v = Math.exp(-(((u - (.08 + p * .84)) / .19) ** 2)) * (.82 + .18 * Math.sin(t * 2.4 + rnd[i] * 9)) + .03;
    c.fillStyle = u > .53 ? RED : INK;
    c.beginPath(); c.roundRect(i * bw + 2, h - 6 - v * h * .8, bw - 4, v * h * .8, 3); c.fill();
  }
  const x = (.08 + p * .84) * w;
  c.fillStyle = INK; c.beginPath(); c.moveTo(x, 20); c.lineTo(x - 9, 6); c.lineTo(x + 9, 6); c.fill();
}
function high({ ctx: c, w, h }, p, t) {
  const n = 48, bw = w / n, cut = Math.round(n * .7);
  c.fillStyle = '#F0F5F7'; c.fillRect(cut * bw, 0, w, h);
  for (let i = 0; i < n; i++) {
    const wob = .85 + .15 * Math.sin(t * 3 + rnd[i] * 9);
    const v = i < cut ? (.75 * Math.exp(-i / 17) + .12 * rnd[i]) * wob : (.03 + p * (.45 + .5 * rnd[i])) * wob;
    c.fillStyle = i < cut ? '#9AA8B3' : p > toPos(SIGNS[2], .01) ? RED : INK;
    c.beginPath(); c.roundRect(i * bw + 2, h - 6 - v * h * .82, bw - 4, v * h * .82, 3); c.fill();
  }
}
function rhythm({ ctx: c, w, h }, p, t) {
  const n = 14, mid = h / 2;
  line(c, [[0, mid], [w, mid]], PALE, 2);
  for (let i = 0; i < n; i++) {
    const x = ((i + .5) / n) * w, amp = clamp(.45 + (rnd[i + 20] - .5) * p * 1.9, .05, 1);
    const pulse = 1 + .1 * Math.max(0, Math.sin(t * 3 - i * .7));
    c.fillStyle = p > .25 && Math.abs(amp - .45) > .22 ? RED : INK;
    const s = amp * h * .9 * pulse;
    c.beginPath(); c.roundRect(x - 7, mid - s / 2, 14, s, 7); c.fill();
  }
}
function impacts({ ctx: c, w, h }, p, t) {
  const n = Math.round(p * 40), base = h - 14, pts = [[0, base]];
  const at = Array.from({ length: n }, (_, i) => (.02 + .96 * rnd[i + 40]) * w).sort((a, b) => a - b);
  at.forEach((x, i) => {
    const top = base - h * (.4 + .45 * rnd[i + 90]) * (.96 + .04 * Math.sin(t * 5 + i));
    pts.push([x - 4, base], [x, top], [x + 4, base]);
  });
  pts.push([w, base]);
  line(c, pts, n > 10 ? RED : INK, 3.5);
}
function loud({ ctx: c, w, h }, p, t) {
  const n = 90, mid = h / 2, bw = w / n;
  c.fillStyle = p > .5 ? RED : INK;
  for (let i = 0; i < n; i++) {
    const u = i / n;
    const v = clamp(.42 + p * .55 * Math.sin(u * 15 + t) + .06 * (rnd[i] - .5), .04, 1) * h * .9;
    c.beginPath(); c.roundRect(i * bw + 1.5, mid - v / 2, bw - 3, v, 3); c.fill();
  }
}

export function initSigns(measured) {
  const list = $('#sign-list'), range = $('#sign-range'), marks = $('#gauge-marks');
  const recordings = { 'train_sound.mp3': Object.fromEntries(measured.signs.map((s) => [s.key, s.value])) };
  let label = 'train_sound.mp3';
  let now = 0;
  const pos = SIGNS.map((s) => toPos(s, recordings[label][s.key]));
  let visible = false;

  const view = fitCanvas($('#sign-canvas'), (v) => paint(v));
  function paint(v = view, t = performance.now() / 1000) {
    if (!v?.w) return;
    v.ctx.clearRect(0, 0, v.w, v.h);
    SIGNS[now].draw(v, pos[now], calm ? 0 : t);
  }
  function loop() { if (!visible) return; paint(); if (!calm) requestAnimationFrame(loop); }
  onScreen($('#sign-canvas'), (v) => { const start = v && !visible; visible = v; if (start) loop(); });

  SIGNS.forEach((s, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.id = `sign-${i}`;
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-controls', 'sign-view');
    b.innerHTML = `<span>${s.name}</span><span class="dot"></span>`;
    b.addEventListener('click', () => select(i));
    list.append(b);
  });
  tabKeys(list, (tab) => select([...list.children].indexOf(tab)));

  function read() {
    const s = SIGNS[now], v = toVal(s, pos[now]), hit = v > s.limit;
    $('#sign-value').textContent = s.show(v);
    range.setAttribute('aria-valuetext', `${s.show(v)}, ${hit ? 'over' : 'under'} the limit`);
    const lamp = $('#sign-lamp');
    lamp.textContent = hit ? 'Over the limit' : 'Under the limit';
    lamp.classList.toggle('hit', hit);
    [...list.children].forEach((b, i) => {
      const over = toVal(SIGNS[i], pos[i]) > SIGNS[i].limit;
      b.lastElementChild.className = `dot ${over ? 'hit' : 'ok'}`;
    });
    if (calm) paint();
  }
  function select(i) {
    now = i;
    const s = SIGNS[i];
    [...list.children].forEach((b, k) => { b.setAttribute('aria-selected', k === i); b.tabIndex = k === i ? 0 : -1; });
    $('#sign-view').setAttribute('aria-labelledby', `sign-${i}`);
    $('#sign-text').textContent = s.text;
    range.setAttribute('aria-label', s.name);
    range.value = pos[i] * 1000;
    const limit = toPos(s, s.limit);
    range.style.setProperty('--l', `${limit * 100}%`);
    const mine = toPos(s, recordings[label][s.key]);
    marks.innerHTML = `<span class="limit" style="left:${clamp(limit, .06, .94) * 100}%">Limit</span>`;
    $('#sign-limit').textContent = `Limit ${s.show(s.limit)}. ${label === 'train_sound.mp3' ? 'The sample recording' : 'Your last recording'} measured ${s.show(recordings[label][s.key])}.`;
    range.dataset.mine = mine;
    read();
    paint();
  }
  range.addEventListener('input', () => { pos[now] = range.value / 1000; read(); });
  document.addEventListener('rail:analysed', ({ detail }) => {
    label = detail.file;
    recordings[label] = detail.features;
    SIGNS.forEach((s, i) => { pos[i] = toPos(s, detail.features[s.key]); });
    select(now);
  });
  select(0);
}
