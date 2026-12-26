import { $, $$, calm, tabKeys } from './util.js';
import { TAPPER_CSS, mountTapper } from './tapper.js';
import { initRail } from './rail.js';
import { initAnalyzer } from './analyzer.js';
import { initSignal } from './signal.js';
import { initSigns } from './signs.js';
import { initFaults } from './faults.js';

gsap.registerPlugin(ScrollTrigger);
document.head.append(Object.assign(document.createElement('style'), { textContent: TAPPER_CSS }));

/* Header: solid after the hero starts to leave, hides on the way down. */
const bar = $('.bar'), menu = $('.menu'), nav = $('#nav');
const toggle = (open) => { nav.classList.toggle('open', open); menu.setAttribute('aria-expanded', open); $('.menu-word').textContent = open ? 'Close' : 'Menu'; };
let last = scrollY;
addEventListener('scroll', () => {
  bar.classList.toggle('solid', scrollY > 30);
  if (Math.abs(scrollY - last) < 6) return;
  bar.classList.toggle('away', scrollY > last && scrollY > 500 && !nav.classList.contains('open'));
  last = scrollY;
}, { passive: true });
menu.addEventListener('click', () => toggle(!nav.classList.contains('open')));
nav.addEventListener('click', (e) => { if (e.target.closest('a')) toggle(false); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && nav.classList.contains('open')) { toggle(false); menu.focus(); } });
document.addEventListener('click', (e) => { if (!bar.contains(e.target)) toggle(false); });

let revealBoard = () => {};
initRail();
initAnalyzer();
fetch('/static/data/faults.json').then((r) => r.json()).then((peaks) => { initFaults(peaks); revealBoard(); });

fetch('/static/data/signal.json').then((r) => r.json()).then((data) => { initSigns(data); initSignal(data); ScrollTrigger.refresh(); });

/* Measured results of the model in use */
fetch('/api/model').then((r) => r.json()).then((m) => {
  $$('[data-model=features]').forEach((el) => { el.textContent = m.features; });
  const values = { caught: m.test.caught, alarms: m.test.false_alarms, harsh: m.harsh?.caught, learned: m.training_recordings };
  $$('[data-count]').forEach((el) => {
    const end = values[el.dataset.count];
    if (end === undefined) { el.parentElement.hidden = true; return; }
    const show = (v) => { el.textContent = el.dataset.count === 'learned' ? Math.round(v).toLocaleString('en') : `${Math.round(v * 100)}%`; };
    show(end);
    if (calm) return;
    const n = { v: 0 };
    gsap.to(n, { v: end, duration: 1.3, ease: 'power3.out', onUpdate: () => show(n.v), scrollTrigger: { trigger: '#posts', start: 'top 88%', once: true } });
  });
  $('#posts-note').textContent = `Measured on ${m.test.recordings.toLocaleString('en')} recordings kept out of training. The model learned from ${m.source}${m.harsh ? ', so expect different results on real track until you train it on your own recordings' : ''}.`;
});

/* Workspace tabs */
const tabs = $('.work-tabs'), shot = $('#work-shot');
const pick = (tab) => {
  $$('[role=tab]', tabs).forEach((t) => { t.setAttribute('aria-selected', t === tab); t.tabIndex = t === tab ? 0 : -1; });
  $('#work-panel').setAttribute('aria-labelledby', tab.id);
  $('#work-text').textContent = tab.dataset.text;
  shot.src = `/static/img/shot-${tab.dataset.shot}.webp`;
  shot.alt = `The ${tab.textContent} page in the workspace`;
  if (!calm) gsap.fromTo(shot, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: .5, ease: 'power3.out' });
};
tabs.addEventListener('click', (e) => { const t = e.target.closest('[role=tab]'); if (t) pick(t); });
tabKeys(tabs, pick);

/* Testimonials: shown only when someone has added real ones. */
fetch('/static/data/testimonials.json').then((r) => r.json()).then((quotes) => {
  if (!quotes.length) return;
  $('#quote-row').append(...quotes.map(({ quote, name, role }) => {
    const f = document.createElement('figure'), q = document.createElement('blockquote'), c = document.createElement('figcaption'), b = document.createElement('b');
    q.textContent = quote; b.textContent = name; c.append(b, role || ''); f.append(q, c);
    return f;
  }));
  $('#quotes').hidden = false;
  ScrollTrigger.refresh();
}).catch(() => {});

mountTapper($('#q-tapper'));
const goodbye = mountTapper($('#last-tapper'), 'idle', { hammer: false });

/* A passing train for the last scene. */
const coach = (x) => `<g transform="translate(${x})"><rect y="22" width="290" height="92" rx="10" fill="#1F5F86"/><rect y="78" width="290" height="10" fill="#F0F5F7"/>${[0, 1, 2, 3, 4].map((i) => `<rect x="${22 + i * 51}" y="40" width="37" height="28" rx="5" fill="#CFE6F2"/>`).join('')}<rect x="6" y="114" width="278" height="8" fill="#12181F"/>${[42, 80, 210, 248].map(wheel).join('')}<rect x="288" y="100" width="16" height="6" fill="#12181F"/></g>`;
const wheel = (x) => `<g class="wheel"><circle cx="${x}" cy="129" r="14" fill="#33404B"/><circle cx="${x}" cy="129" r="6" fill="#8D9BA6"/><path d="M${x} 116v26M${x - 13} 129h26" stroke="#8D9BA6" stroke-width="2.5"/></g>`;
$('#train').innerHTML = `<svg viewBox="0 0 1220 144" aria-hidden="true">${coach(0)}${coach(304)}${coach(608)}<g transform="translate(912)"><path d="M0 32Q0 22 10 22H200Q232 22 252 48L284 84Q292 94 292 104V114H0Z" fill="#12181F"/><path d="M0 78H280L289 88H0Z" fill="#FFC52E"/><path d="M196 38H206Q222 38 232 50L244 66H196Z" fill="#CFE6F2"/>${[0, 1, 2, 3].map((i) => `<rect x="${24 + i * 40}" y="42" width="26" height="5" rx="2" fill="#46535F"/><rect x="${24 + i * 40}" y="53" width="26" height="5" rx="2" fill="#46535F"/>`).join('')}<circle cx="276" cy="100" r="6" fill="#FFF1C9"/><rect x="6" y="114" width="280" height="8" fill="#12181F"/>${[42, 80, 206, 244].map(wheel).join('')}</g></svg>`;

// The train pulls up just short of Tapper at every screen size.
const stopAt = () => $('#last-tapper').offsetLeft - 28 - $('#train').offsetWidth;

if (calm) {
  gsap.set('#train', { transform: 'none', x: stopAt() });
} else {
  gsap.set('#train', { transform: 'none' });
  const pass = { trigger: '.last', start: 'top 75%', end: 'bottom bottom', scrub: 1 };
  gsap.fromTo('#train', { x: () => -$('#train').offsetWidth }, { x: stopAt, ease: 'none', scrollTrigger: { ...pass, invalidateOnRefresh: true, onUpdate: (t) => { goodbye.mood = t.progress > .55 ? 'happy' : 'listen'; } } });
  gsap.to('.wheel', { rotation: 1080, transformOrigin: '50% 50%', ease: 'none', scrollTrigger: pass });

  $$('[data-reveal]').forEach((el) => {
    gsap.from(el, { y: 44, opacity: 0, duration: .9, ease: 'power3.out', scrollTrigger: { trigger: el, start: 'top 88%', once: true } });
  });
  revealBoard = () => ScrollTrigger.create({ trigger: '#board', start: 'top 82%', once: true, onEnter: () => gsap.from('#board li', { opacity: 0, x: -40, duration: .7, stagger: .09, ease: 'power3.out' }) });
  gsap.from('.shot', { y: 90, scale: .94, ease: 'none', scrollTrigger: { trigger: '.shot', start: 'top bottom', end: 'top 35%', scrub: .6 } });
  gsap.to('.hero-copy', { yPercent: 16, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
}
addEventListener('load', () => ScrollTrigger.refresh());
