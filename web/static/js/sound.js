// All sound is synthesised, starts only after a click, and has a mute switch.
import { seeded } from './util.js';

let ctx;
let current;
let stored = null;
try { stored = localStorage.getItem('rail-muted'); } catch { /* storage blocked */ }
export let muted = stored === '1';

export function setMuted(value) {
  muted = value;
  try { localStorage.setItem('rail-muted', value ? '1' : '0'); } catch { /* storage blocked */ }
  if (value) stop();
}

function audio() {
  ctx ||= new (window.AudioContext || window.webkitAudioContext)();
  if (ctx.state === 'suspended') ctx.resume();
  return ctx;
}

/** One hammer blow. Sound steel rings on; cracked steel stops short. */
export function strike(cracked) {
  if (muted) return;
  const ac = audio();
  const t = ac.currentTime;
  const partials = cracked ? [[190, .5, .09], [331, .3, .06], [1240, .07, .03]] : [[830, .2, 1.5], [2291, .1, .9], [4490, .045, .45]];
  for (const [freq, gain, decay] of partials) {
    const osc = ac.createOscillator();
    const amp = ac.createGain();
    osc.frequency.value = freq;
    osc.type = cracked ? 'triangle' : 'sine';
    amp.gain.setValueAtTime(gain, t);
    amp.gain.exponentialRampToValueAtTime(.0001, t + decay);
    osc.connect(amp).connect(ac.destination);
    osc.start(t);
    osc.stop(t + decay);
  }
}

// The four recipes from generate_sample_data.py, ported line for line.
export const RATE = 22050;
export const SECONDS = 3;
const cache = {};

export function synth(kind) {
  if (cache[kind]) return cache[kind];
  const n = RATE * SECONDS;
  const out = new Float32Array(n);
  const rand = seeded({ healthy: 4, crack: 11, corrugation: 23, weld: 31 }[kind]);
  const gauss = () => Math.sqrt(-2 * Math.log(rand() + 1e-9)) * Math.cos(6.28318 * rand());
  const TAU = Math.PI * 2;
  const healthy = kind === 'healthy';
  for (let i = 0; i < n; i++) {
    const t = i / RATE;
    let v = healthy
      ? .3 * Math.sin(TAU * 80 * t) + .2 * Math.sin(TAU * 120 * t) + .15 * Math.sin(TAU * 150 * t) + .2 * Math.sin(TAU * 2.5 * t) ** 2
      : .25 * Math.sin(TAU * 80 * t) + .15 * Math.sin(TAU * 120 * t);
    if (kind === 'corrugation') v += .4 * Math.sin(TAU * 35 * t) * Math.sin(TAU * 1500 * t);
    if (kind === 'weld') v += .5 * Math.abs(Math.sin(TAU * 1.5 * t)) ** 8 * Math.sin(TAU * 500 * t);
    out[i] = v + (healthy ? .05 : .1) * gauss();
  }
  if (kind === 'crack') {
    const len = Math.floor(.01 * RATE);
    for (let k = 0; k < 11; k++) {
      const at = Math.floor(rand() * (n - len));
      for (let j = 0; j < len; j++) out[at + j] += .6 * Math.exp(-10 * j / len) * Math.sin(TAU * 3000 * j / RATE);
    }
  }
  let peak = 0;
  for (const v of out) peak = Math.max(peak, Math.abs(v));
  for (let i = 0; i < n; i++) out[i] = out[i] / peak * .8;
  return (cache[kind] = out);
}

export function stop() {
  if (!current) return;
  const { source, done } = current;
  current = null;
  source.onended = null;
  source.stop();
  done();
}

/** Plays a recipe. `progress()` returns 0 to 1 while it runs. */
export function playSynth(kind, done) {
  stop();
  const ac = audio();
  const data = synth(kind);
  const buffer = ac.createBuffer(1, data.length, RATE);
  buffer.copyToChannel(data, 0);
  const source = ac.createBufferSource();
  const amp = ac.createGain();
  amp.gain.value = .55;
  source.buffer = buffer;
  source.connect(amp).connect(ac.destination);
  const start = ac.currentTime;
  source.start();
  current = { source, done };
  source.onended = () => { current = null; done(); };
  return () => Math.max(0, (ac.currentTime - start) / SECONDS);
}
