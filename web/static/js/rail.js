// The hero: a rail you can strike. A blow sends a wave along the steel and
// through the headline. Past the crack, the wave dies.
import { $, calm, clamp, fitCanvas, onScreen, seeded } from './util.js';
import { mountTapper } from './tapper.js';
import { muted, setMuted, strike } from './sound.js';

const TOP = 26;       // y of the running surface inside the canvas
const SPEED = 1050;   // px per second
const LIFE = 2.6;     // seconds until a wave is forgotten
const CONTACT = 204 / 260; // where the hammer lands, as a share of Tapper's width

export function initRail() {
  const canvas = $('#rail');
  const track = $('#track');
  const holder = $('#hero-tapper');
  const note = $('#track-text');
  const letters = splitHeadline();
  const tapper = mountTapper(holder, 'idle');
  const waves = [];
  let visible = true;
  let frame = 0;
  let crackX = 0;
  let found = false;
  let size = { w: 220, h: 203 };
  let x = 0;
  let busy = null;
  let userActed = false;
  let backdrop;

  const view = fitCanvas(canvas, (v) => {
    crackX = v.w * (v.w < 600 ? .86 : .885);
    size = { w: holder.offsetWidth, h: holder.offsetHeight };
    holder.style.bottom = `${v.h - TOP - size.h * 8 / 240}px`;
    x = clamp(x || v.w * (v.w < 600 ? .3 : .56), 0, v.w - size.w);
    gsap.set(holder, { x });
    backdrop = paintBed(v);
    measureLetters();
    draw(v);
  });

  function splitHeadline() {
    const all = [];
    document.querySelectorAll('.ring-type .line').forEach((line) => {
      const text = line.textContent;
      line.textContent = '';
      for (const c of text) {
        const s = document.createElement('span');
        s.className = 'ch';
        s.textContent = c;
        line.append(s);
        all.push({ el: s, x: 0, y: 0 });
      }
    });
    return all;
  }
  function measureLetters() {
    for (const l of letters) l.x = l.el.offsetLeft + l.el.offsetWidth / 2 + l.el.offsetParent.offsetLeft;
  }
  document.fonts?.ready.then(measureLetters);

  /** Vertical movement of the steel at px, summed over every live wave. */
  function shift(px, now) {
    let y = 0;
    for (const w of waves) {
      const age = (now - w.t) / 1000;
      const d = Math.abs(px - w.x);
      const lag = age - d / SPEED;
      if (lag < 0) continue;
      let amp = w.power * Math.exp(-lag * (w.dull ? 16 : 3.4)) * Math.exp(-d / (w.dull ? 120 : 1500));
      if (!w.dull && (px - crackX) * (w.x - crackX) < 0) amp *= .08;
      y += amp * Math.sin(lag * 46);
    }
    return y;
  }

  function paintBed({ w, h }) {
    const bed = document.createElement('canvas');
    const dpr = Math.min(devicePixelRatio || 1, 2);
    bed.width = w * dpr; bed.height = h * dpr;
    const c = bed.getContext('2d');
    c.scale(dpr, dpr);
    const rand = seeded(7);
    const base = TOP + 76;
    c.fillStyle = '#7E8A93';
    c.fillRect(0, base + 14, w, h);
    const tones = ['#8F9BA4', '#6F7B85', '#A3AEB5', '#5F6B75', '#98A3AA'];
    for (let row = 0; row < 9; row++) {
      for (let px = -10; px < w + 20; px += 13 + rand() * 9) {
        const s = 7 + rand() * 7;
        const cy = base + 12 + row * 11 + rand() * 6;
        c.fillStyle = tones[Math.floor(rand() * tones.length)];
        c.beginPath();
        for (let k = 0; k < 6; k++) {
          const a = k / 6 * 6.283 + rand() * .5;
          c.lineTo(px + Math.cos(a) * s * (.75 + rand() * .4), cy + Math.sin(a) * s * .72);
        }
        c.fill();
      }
    }
    const gap = w < 600 ? 104 : 136;
    for (let px = gap * .3; px < w + gap; px += gap) {
      c.fillStyle = '#C9CFD1'; c.fillRect(px - 37, base, 74, 7);
      c.fillStyle = '#A9B2B7'; c.fillRect(px - 37, base + 7, 74, 21);
    }
    const shade = c.createLinearGradient(0, base, 0, h);
    shade.addColorStop(0, 'rgba(16,22,29,0)'); shade.addColorStop(1, 'rgba(16,22,29,.5)');
    c.fillStyle = shade; c.fillRect(0, base, w, h);
    return bed;
  }

  function draw({ ctx: c, w, h }) {
    const now = performance.now();
    c.clearRect(0, 0, w, h);
    c.drawImage(backdrop, 0, 0, w, h);
    const pts = [];
    for (let px = -8; px <= w + 8; px += 8) pts.push([px, waves.length ? shift(px, now) : 0]);
    const band = (a, b, fill) => {
      c.beginPath();
      pts.forEach(([px, d]) => c.lineTo(px, TOP + a + d));
      for (let i = pts.length - 1; i >= 0; i--) c.lineTo(pts[i][0], TOP + b + pts[i][1]);
      c.fillStyle = fill;
      c.fill();
    };
    band(66, 78, '#3B4854'); band(64, 68, '#6B7A86');    // foot
    band(22, 66, '#46545F'); band(22, 30, '#2B363F');    // web, shaded under the head
    band(0, 24, '#66747F'); band(0, 6, '#DDE6EA'); band(6, 10, '#9BA9B3'); // head

    const jx = w * .17;
    const jd = shift(jx, now);
    c.fillStyle = '#33404B'; c.fillRect(jx - 62, TOP + 33 + jd, 124, 25);
    c.fillStyle = '#56646F'; c.fillRect(jx - 62, TOP + 33 + jd, 124, 4);
    c.fillStyle = '#93A1AB';
    for (const o of [-45, -16, 16, 45]) { c.beginPath(); c.arc(jx + o, TOP + 47 + jd, 5, 0, 7); c.fill(); }
    c.fillStyle = '#1B242C'; c.fillRect(jx - 1, TOP + jd, 2, 24);

    const cd = shift(crackX, now);
    c.beginPath();
    [[0, 0], [3, 9], [-3, 17], [5, 28], [0, 38], [7, 49], [3, 56]].forEach(([a, b]) => c.lineTo(crackX + a, TOP + b + cd));
    c.lineJoin = 'round';
    c.strokeStyle = found ? '#FFC52E' : '#141B22';
    c.lineWidth = found ? 3.5 : 2;
    c.stroke();

    if (waves.length) {
      c.lineCap = 'round';
      for (let i = 1; i < pts.length; i++) {
        const glow = Math.min(1, Math.abs(pts[i][1]) / 5);
        if (glow < .04) continue;
        c.strokeStyle = `rgba(255,197,46,${glow})`;
        c.lineWidth = 5;
        c.beginPath();
        c.moveTo(pts[i - 1][0], TOP + 2 + pts[i - 1][1]);
        c.lineTo(pts[i][0], TOP + 2 + pts[i][1]);
        c.stroke();
      }
    }
  }

  function tick() {
    const now = performance.now();
    while (waves.length && now - waves[0].t > LIFE * 1000) waves.shift();
    if (visible) {
      draw(view);
      for (const l of letters) {
        const y = waves.length ? shift(l.x, now) * 2.1 : 0;
        if (Math.abs(y - l.y) > .05 || (!y && l.y)) l.el.style.transform = y ? `translateY(${y.toFixed(2)}px)` : '';
        l.y = y;
      }
    }
    frame = waves.length ? requestAnimationFrame(tick) : 0;
  }

  function roomFrom() {
    const side = $('.hero-side').getBoundingClientRect(), rail = canvas.getBoundingClientRect();
    const clear = rail.top + TOP - size.h > side.bottom;
    return clear ? -Infinity : side.right - size.w * .1;
  }

  function hit(px, silent) {
    const cracked = Math.abs(px - crackX) < Math.max(34, view.w * .03);
    if (!silent) strike(cracked);
    if (!calm) {
      waves.push({ x: px, t: performance.now(), power: (cracked ? 9 : 11) * (view.w < 600 ? .6 : 1), dull: cracked });
      if (!frame) frame = requestAnimationFrame(tick);
    }
    tapper.mood = cracked ? 'alarm' : silent ? 'idle' : 'happy';
    if (cracked && !silent) {
      found = true;
      note.textContent = 'That one’s cracked. The steel can’t carry the note.';
      draw(view);
    } else if (!silent) {
      note.textContent = found ? 'Clear ring. Sound steel.' : 'Clear ring. Sound steel. Try another spot.';
    }
    gsap.delayedCall(2.2, () => { if (!busy) tapper.mood = 'idle'; });
  }

  /** Tapper hops to a spot, swings, and the rail answers. */
  function tapAt(px, silent = false) {
    busy?.kill();
    busy = null;
    gsap.set(holder, { y: 0 });
    const to = clamp(px - size.w * CONTACT, -size.w * .3, view.w - size.w * .85);
    // Under the copy there is no room for Tapper, so the rail answers alone.
    if (to < roomFrom()) return hit(px, silent);
    const far = Math.abs(to - x);
    x = to;
    if (calm) {
      gsap.set(holder, { x: to, y: 0 });
      return hit(px, silent);
    }
    tapper.mood = 'idle';
    const hops = far < 6 ? 0 : clamp(Math.round(far / 260), 1, 3);
    const tl = gsap.timeline({ onComplete: () => { busy = null; } });
    busy = tl;
    if (hops) {
      const step = .27;
      tl.to(holder, { x: to, duration: hops * step, ease: 'none' }, 0);
      tl.to(holder, { y: -46, duration: step / 2, ease: 'power2.out', yoyo: true, repeat: hops * 2 - 1 }, 0);
      tl.set(holder, { y: 0 });
    }
    tl.to(tapper.swing, { '--swing': '-82deg', duration: .16, ease: 'power2.out' })
      .to(tapper.swing, { '--swing': '52deg', duration: .11, ease: 'power3.in' })
      .add(() => hit(px, silent))
      .to(tapper.swing, { '--swing': '-62deg', duration: .6, ease: 'elastic.out(1,.6)' }, '+=.1');
  }

  canvas.addEventListener('click', (e) => { userActed = true; tapAt(e.offsetX); });

  const stops = [.74, .6, null, .5]; // null is the crack
  let at = 0;
  $('#tap-next').addEventListener('click', () => {
    userActed = true;
    const s = stops[at++ % stops.length];
    tapAt(s === null ? crackX : view.w * s);
  });

  const mute = $('#mute');
  const showMute = () => { mute.textContent = muted ? 'Sound off' : 'Sound on'; mute.setAttribute('aria-pressed', muted); };
  mute.addEventListener('click', () => { setMuted(!muted); showMute(); });
  showMute();

  if (!calm && matchMedia('(hover:hover)').matches) {
    const mx = gsap.quickTo(tapper.look, 'x', { duration: .4 });
    const my = gsap.quickTo(tapper.look, 'y', { duration: .4 });
    track.parentElement.addEventListener('pointermove', (e) => {
      const r = holder.getBoundingClientRect();
      mx(clamp((e.clientX - r.left - r.width / 2) / 60, -4.5, 4.5));
      my(clamp((e.clientY - r.top - r.height / 3) / 60, -4, 5));
    }, { passive: true });
  }
  onScreen(track, (v) => { visible = v; });

  // Entrance: Tapper drops in and strikes once, silently.
  if (!calm) {
    gsap.from(holder, { y: -340, duration: .55, ease: 'power3.in', delay: .15, onComplete: () => {
      gsap.fromTo(tapper.svg, { scaleY: .82, scaleX: 1.1, transformOrigin: '46% 97%' }, { scaleY: 1, scaleX: 1, duration: .7, ease: 'elastic.out(1,.45)' });
      gsap.delayedCall(.45, () => { if (!userActed) tapAt(x + size.w * CONTACT, true); });
    } });
    gsap.from('.hero-side, .track-note, .track-tools', { opacity: 0, y: 14, duration: .7, stagger: .1, delay: .2, ease: 'power3.out' });
  }
}
