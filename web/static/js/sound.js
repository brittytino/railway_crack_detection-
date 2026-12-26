// Hammer blows are synthesised; the fault board plays short clips. Nothing
// sounds before a click.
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

/** Plays one clip at a time. */
export function playClip(url, done) {
  stop();
  const clip = new Audio(url);
  current = { clip, done };
  clip.addEventListener('ended', stop);
  clip.play().catch(() => { if (current?.clip === clip) stop(); });
  return () => (clip.duration ? clip.currentTime / clip.duration : 0);
}

export function stop() {
  if (!current) return;
  const { clip, done } = current;
  current = null;
  clip.pause();
  done();
}
